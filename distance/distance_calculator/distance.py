#!/usr/bin/env python3

import argparse
import collections
import functools
import networkx as nx

bb_weights = {}
target_nodes = []


def parse_weight(parts):
  if len(parts) == 1:
    return 100
  if len(parts) == 2:
    weight = int(parts[1])
    if 0 < weight <= 2147483647:
      return weight
  raise ValueError('Target weight must be a positive 32-bit integer; expected name [weight]')


class memoize:
  # From https://github.com/S2E/s2e-env/blob/master/s2e_env/utils/memoize.py

  def __init__(self, func):
    self._func = func
    self._cache = {}

  def __call__(self, *args):
    if not isinstance(args, collections.abc.Hashable):
      return self._func(args)

    if args in self._cache:
      return self._cache[args]

    value = self._func(*args)
    self._cache[args] = value
    return value

  def __repr__(self):
    # Return the function's docstring
    return self._func.__doc__

  def __get__(self, obj, objtype):
    # Support instance methods
    return functools.partial(self.__call__, obj)


#################################
# Get graph node name
#################################
def node_name (name):
  if is_cg:
    return "\"{%s}\"" % name
  else:
    return "\"{%s:" % name

#################################
# Find the graph node for a name
#################################
@memoize
def find_nodes (name):
  n_name = node_name (name)
  return [n for n, d in G.nodes(data=True) if n_name in d.get('label', '')]

##################################
# Calculate Dynamic Weighted Distance
##################################
def distance (name):
  if name.endswith(":"):
    name = name[:-1]

  if not is_cg and name in bb_distance.keys():
    closest_idx = -1
    closest_dist = None
    current_nodes = find_nodes(name)
    for idx, _t_name, nodes in target_nodes:
      best = None
      for n in current_nodes:
        for t in nodes:
          try:
            path_len = nx.dijkstra_path_length(G, n, t)
            if best is None or path_len < best:
              best = path_len
          except nx.NetworkXNoPath:
            pass
      if best is not None and (closest_dist is None or best < closest_dist):
        closest_idx = idx
        closest_dist = best
    if closest_dist is None:
      closest_dist = -1
    out.write(name)
    out.write(",")
    out.write(str(10 * bb_distance[name]))
    out.write(",")
    out.write(str(closest_idx))
    out.write(",")
    out.write(str(closest_dist))
    out.write("\n")
    return
  distance = -1
  closest_idx = -1
  closest_dist = -1.0
  for n in find_nodes (name):
    d = 0.0
    total_weight = 0.0

    if is_cg:
      # Weighted harmonic distance for call graph
      for t, weight, t_idx in targets:
        try:
          shortest = nx.dijkstra_path_length (G, n, t)
          # Weighted contribution: weight / (1 + shortest)
          d += weight / (1.0 + shortest)
          total_weight += weight
          if closest_idx < 0 or shortest < closest_dist:
            closest_idx = t_idx
            closest_dist = shortest
        except nx.NetworkXNoPath:
          pass
    else:
      # Weighted harmonic distance for control flow graph
      for t_name, bb_d in bb_distance.items():
        di = 0.0
        weight_i = 1.0
        # Get weight for this target if available
        if t_name in bb_weights:
          weight_i = float(bb_weights[t_name])

        ii = 0
        for t in find_nodes(t_name):
          try:
            shortest = nx.dijkstra_path_length(G, n, t)
            # Weighted contribution
            di += weight_i / (1.0 + 10 * bb_d + shortest)
            ii += 1
          except nx.NetworkXNoPath:
            pass
        if ii != 0:
          d += di / ii
          total_weight += weight_i

      for idx, t_name, nodes in target_nodes:
        shortest = None
        for t in nodes:
          try:
            path_len = nx.dijkstra_path_length(G, n, t)
            if shortest is None or path_len < shortest:
              shortest = path_len
          except nx.NetworkXNoPath:
            pass
        if shortest is not None:
          if closest_idx < 0 or shortest < closest_dist:
            closest_idx = idx
            closest_dist = shortest

    # Final distance: total_weight / weighted_harmonic_sum
    if d != 0 and (distance == -1 or distance > total_weight / d) :
      distance = total_weight / d

  if distance != -1:
    out.write (name)
    out.write(",")
    out.write (str (distance))
    out.write(",")
    out.write(str(closest_idx))
    out.write(",")
    out.write(str(closest_dist))
    out.write ("\n")

if __name__ == '__main__':
  parser = argparse.ArgumentParser ()
  parser.add_argument ('-d', '--dot', type=str, required=True, help="Path to dot-file representing the graph.")
  parser.add_argument ('-t', '--targets', type=str, required=True, help="Path to file specifying Target nodes.")
  parser.add_argument ('-o', '--out', type=str, required=True, help="Path to output file containing distance for each node.")
  parser.add_argument ('-n', '--names', type=str, required=True, help="Path to file containing name for each node.")
  parser.add_argument ('-c', '--cg_distance', type=str, help="Path to file containing call graph distance.")
  parser.add_argument ('-s', '--cg_callsites', type=str, help="Path to file containing mapping between basic blocks and called functions.")

  args = parser.parse_args ()

  print ("\nParsing %s .." % args.dot)
  G = nx.DiGraph(nx.drawing.nx_pydot.read_dot(args.dot))
  print (G)

  is_cg = "Call graph" in str(G)
  print ("\nWorking in %s mode.." % ("CG" if is_cg else "CFG"))

  # Process as ControlFlowGraph
  caller = ""
  cg_distance = {}
  bb_distance = {}
  if not is_cg :

    if args.cg_distance is None:
      print ("Specify file containing CG-level distance (-c).")
      exit(1)

    elif args.cg_callsites is None:
      print ("Specify file containing mapping between basic blocks and called functions (-s).")
      exit(1)

    else:

      print ("Loading call-graph distances for CFG '%s'.." % args.dot)

      with open(args.cg_distance, 'r') as f:
        for l in f.readlines():
          s = l.strip().split(",")
          cg_distance[s[0]] = float(s[1])

      if not cg_distance:
        print ("Call graph distance file is empty.")
        exit(0)

      with open(args.cg_callsites, 'r') as f:
        for l in f.readlines():
          s = l.strip().split(",")
          if find_nodes(s[0]):
            if s[1] in cg_distance:
              if s[0] in bb_distance:
                if bb_distance[s[0]] > cg_distance[s[1]]:
                  bb_distance[s[0]] = cg_distance[s[1]]
              else:
                bb_distance[s[0]] = cg_distance[s[1]]

      print ("Adding target BBs with weights (if any)..")
      with open(args.targets, "r") as f:
        for l in f.readlines ():
          l = l.split("#", 1)[0].strip()
          if not l:
            continue
          parts = l.split()
          if len(parts) >= 1:
            # Parse "file:line weight" format
            target_loc = parts[0]
            weight = parse_weight(parts)
            s = target_loc.split("/")
            line = s[len(s) - 1]
            nodes = find_nodes(line)
            target_nodes.append((len(target_nodes), line, nodes))
            if nodes:
              bb_distance[line] = 0  # distance to target is 0
              bb_weights[line] = weight
              print ("Added target BB %s with weight %d!" % (line, weight))

  # Process as CallGraph
  else:

    print ("Loading targets with static weights..")
    with open(args.targets, "r") as f:
      targets = []
      for line in f.readlines ():
        line = line.split("#", 1)[0].strip()
        if not line:
          continue
        # Parse "function_name weight" format
        parts = line.split()
        if len(parts) >= 1:
          func_name = parts[0]
          weight = parse_weight(parts)
          nodes = find_nodes(func_name)
          target_nodes.append((len(target_nodes), func_name, nodes))
          for target in nodes:
            targets.append((target, weight, len(target_nodes) - 1))  # (node, weight, target_idx)

    if (not targets and is_cg):
      print ("No targets available")
      exit(0)

  print ("Calculating distance..")
  with open(args.out, "w") as out, open(args.names, "r") as f:
    for line in f.readlines():
      distance (line.strip())
