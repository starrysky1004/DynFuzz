#!/usr/bin/env python3
"""Add explicitly supplied directed edges to a call graph or CFG DOT file."""
import argparse

import networkx as nx


class AddEdge:
    def run(self):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('-d', '--dot', required=True, help='Graph DOT file to update')
        parser.add_argument('-e', '--extra_edges', required=True,
                            help='Edge file: source -> destination [destination ...]')
        args = parser.parse_args()
        self.G = nx.DiGraph(nx.drawing.nx_pydot.read_dot(args.dot))
        self.is_cg = 'Call graph' in self.G.name
        self.was_added = False
        before = nx.number_weakly_connected_components(self.G)
        try:
            with open(args.extra_edges, encoding='utf-8') as stream:
                for number, line in enumerate(stream, 1):
                    self.parse_edges(line, number)
        except ValueError as error:
            parser.error(str(error))
        if self.was_added:
            nx.drawing.nx_pydot.write_dot(self.G, args.dot)
        after = nx.number_weakly_connected_components(self.G)
        print(f'Weakly connected components: {before} -> {after}')

    def node_name(self, name):
        return f'"{{{name}}}"' if self.is_cg else f'"{{{name}:'

    def find_nodes(self, name):
        label = self.node_name(name)
        return [node for node, data in self.G.nodes(data=True)
                if label in data.get('label', '')]

    def parse_edges(self, line, number=1):
        parts = line.split('#', 1)[0].split()
        if not parts:
            return
        if len(parts) < 3 or parts[1] != '->':
            raise ValueError(f'Invalid edge on line {number}; expected source -> destination')
        sources = self.find_nodes(parts[0])
        if not sources:
            return
        for destination in parts[2:]:
            for node in self.find_nodes(destination):
                if not self.G.has_edge(sources[0], node):
                    self.G.add_edge(sources[0], node)
                    self.was_added = True


if __name__ == '__main__':
    AddEdge().run()
