/**
 * This is a C++ port of ./distance.py
 *
 * Loris Reiff <loris.reiff@liblor.ch>
 */

#include <boost/program_options.hpp>
#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/breadth_first_search.hpp>
#include <boost/graph/graphviz.hpp>
#include <boost/algorithm/string.hpp>
#include <boost/lexical_cast.hpp>

#include <iostream>
#include <string>
#include <unordered_map>

namespace po = boost::program_options;
namespace bo = boost;
using std::cout;
using std::cerr;
using std::exception;
using std::unordered_map;

struct Vertex {
    std::string name, label, shape;
};

struct Edge {
    std::string label;
};
typedef bo::property<bo::graph_name_t, std::string> graph_p;
typedef bo::adjacency_list<bo::vecS, bo::vecS, bo::directedS, Vertex, Edge, graph_p> graph_t;
typedef bo::graph_traits<graph_t>::vertex_descriptor vertex_desc;

static bool is_cg;

static inline std::string node_name(const std::string &name) {
    if (is_cg) {
        return "{" + name + "}";
    } else {
        return "{" + name + ":";
    }
}

std::vector<vertex_desc> find_nodes(const graph_t &G, const std::string &name){
    std::string n_name = node_name(name);
    // memoization
    static unordered_map<std::string, std::vector<vertex_desc>> mem;
    auto ver_itr = mem.find(n_name);
    if (ver_itr != mem.end()) return ver_itr->second;

    std::vector<vertex_desc> ret;
    bo::graph_traits<graph_t>::vertex_iterator vi, vi_end;
    for (boost::tie(vi, vi_end) = vertices(G); vi != vi_end; ++vi) {
        if(G[*vi].label.find(n_name) != std::string::npos) {
            ret.push_back(*vi);
        }
    }
    mem[n_name] = ret;
    return ret;
}

// for testing
vertex_desc _get_ver(const graph_t &G, const std::string &name){
    bo::graph_traits<graph_t>::vertex_iterator vi, vi_end;
    for (boost::tie(vi, vi_end) = vertices(G); vi != vi_end; ++vi) {
        if(G[*vi].name.find(name) != std::string::npos) {
            return *vi;
        }
    }
    return -1;
}

inline void init_distances_from(const graph_t &G, vertex_desc from, std::vector<int> &dists) {
    auto dist_pmap = bo::make_iterator_property_map(dists.begin(), get(bo::vertex_index, G));
    auto vis = bo::make_bfs_visitor(bo::record_distances(dist_pmap, bo::on_tree_edge()));
    bo::breadth_first_search(G, from, bo::visitor(vis));
}

void distance(
    const graph_t &G,
    const std::string &name,
    const std::vector<std::pair<vertex_desc, int>> &targets,  // (vertex, weight) pairs
    std::ofstream &out,
    unordered_map<std::string, double> &bb_distance,
    unordered_map<std::string, int> &bb_weights
) {
    if (not is_cg and bb_distance.find(name) != bb_distance.end()) {
        out << name << "," << bo::lexical_cast<std::string>(10 * bb_distance[name]) << "\n";
        return;
    }

    double distance = -1;
    for (vertex_desc n : find_nodes(G, name)) {
        std::vector<int> distances(bo::num_vertices(G), 0);
        init_distances_from(G, n, distances);

        double d = 0.0;
        double total_weight = 0.0;
        if (is_cg) {
            // Weighted harmonic distance for call graph
            for (auto &target_pair : targets) {
                vertex_desc t = target_pair.first;
                int weight = target_pair.second;
                auto shortest = distances[t];           // shortest distance from n to t
                if (shortest == 0 and n != t) continue; // not reachable
                d += weight / (1.0 + static_cast<double>(shortest));
                total_weight += weight;
            }
        } else {
            for (auto &bb_d_entry : bb_distance) {
                double di = 0.0;
                int weight = 100;  // default weight
                // Look up weight for this target
                auto weight_it = bb_weights.find(bb_d_entry.first);
                if (weight_it != bb_weights.end()) {
                    weight = weight_it->second;
                }
                
                unsigned ii = 0;
                for (auto t : find_nodes(G, bb_d_entry.first)) {
                    auto shortest = distances[t];           // shortest distance from n to t
                    if (shortest == 0 and n != t) continue; // not reachable
                    di += weight / (1.0 + 10 * bb_d_entry.second + static_cast<double>(shortest));
                    ++ii;
                }
                if (ii != 0) {
                    d += di / static_cast<double>(ii);
                    total_weight += weight;
                }
            }
        }
        double tmp = (d != 0) ? total_weight / d : -1;
        if (d != 0 and (distance == -1 or distance > tmp)) {
            distance = tmp;
        }
    }

    if (distance != -1) {
        out << name << "," << bo::lexical_cast<std::string>(distance) << "\n";
    }
}

std::vector<std::pair<vertex_desc, int>> cg_calculation(
    graph_t &G,
    std::ifstream &target_stream
) {
    cout << "Loading targets with weights..\n";
    std::vector<std::pair<vertex_desc, int>> targets;  // (vertex, weight) pairs
    for (std::string line; getline(target_stream, line); ) {
        bo::trim(line);
        // Parse "function_name weight" format
        std::vector<std::string> parts;
        bo::algorithm::split(parts, line, bo::is_any_of(" \t"));
        
        if (parts.empty()) continue;
        
        std::string func_name = parts[0];
        int weight = 100;  // default weight
        if (parts.size() >= 2) {
            try {
                weight = std::stoi(parts[1]);
            } catch (...) {
                weight = 100;
            }
        }
        
        for (auto t : find_nodes(G, func_name)) {
            targets.push_back({t, weight});
            cout << "Added target " << func_name << " with weight " << weight << "\n";
        }
    }
    if (targets.empty()) {
        cout << "No targets available\n";
        exit(0);
    }
    return targets;
}

std::vector<std::pair<vertex_desc, int>> cfg_calculation(
    graph_t &G,
    std::ifstream &targets_stream,
    std::ifstream &cg_distance_stream,
    std::ifstream &cg_callsites_stream,
    unordered_map<std::string, double> &cg_distance,
    unordered_map<std::string, double> &bb_distance,
    unordered_map<std::string, int> &bb_weights
) {
    std::vector<std::pair<vertex_desc, int>> targets;
    for (std::string line; getline(cg_distance_stream, line); ) {
        bo::trim(line);
        std::vector<std::string> splits;
        bo::algorithm::split(splits, line, bo::is_any_of(","));;
        assert(splits.size() == 2);
        cg_distance[splits[0]] = std::stod(splits[1]);
    }
    if (cg_distance.empty()) {
        cerr << "Call graph distance file is empty.\n";
        exit(0);
    }

    for (std::string line; getline(cg_callsites_stream, line); ) {
        bo::trim(line);
        std::vector<std::string> splits;
        bo::algorithm::split(splits, line, bo::is_any_of(","));;
        assert(splits.size() == 2);
        if (not find_nodes(G, splits[0]).empty()) {
            if (cg_distance.find(splits[1]) != cg_distance.end()) {
                if (bb_distance.find(splits[0]) != bb_distance.end()) {
                    if (bb_distance[splits[0]] > cg_distance[splits[1]]) {
                        bb_distance[splits[0]] = cg_distance[splits[1]];
                    }
                } else {
                    bb_distance[splits[0]] = cg_distance[splits[1]];
                }
            }
        }
    }
    cout << "Adding target BBs with weights (if any)..\n";
    for (std::string line; getline(targets_stream, line); ) {
        bo::trim(line);
        // Parse "file:line weight" format
        std::vector<std::string> parts;
        bo::algorithm::split(parts, line, bo::is_any_of(" \t"));
        
        if (parts.empty()) continue;
        
        std::string target_loc = parts[0];
        int weight = 100;  // default weight
        if (parts.size() >= 2) {
            try {
                weight = std::stoi(parts[1]);
            } catch (...) {
                weight = 100;
            }
        }
        
        std::vector<std::string> splits;
        bo::algorithm::split(splits, target_loc, bo::is_any_of("/"));;
        size_t found = target_loc.find_last_of('/');
        if (found != std::string::npos)
            target_loc = target_loc.substr(found+1);
        if (not find_nodes(G, splits[0]).empty()) {
            bb_distance[target_loc] = 0.0;
            bb_weights[target_loc] = weight;  // Store weight
            cout << "Added target BB " << target_loc << " with weight " << weight << "!\n";
        }
    }
    return targets;
}

std::ifstream open_file(const std::string &filename) {
    std::ifstream filestream(filename);
    if (not filestream) {
        cerr << "Error: " << strerror(errno) << ": " << filename << "\n";
        exit(1);
    }
    return filestream;
}

int main(int argc, char *argv[]) {
    po::variables_map vm;
    try {
        po::options_description desc("AFLGo distance calculator Port");
        desc.add_options()
                ("help,h", "produce help message")
                ("dot,d", po::value<std::string>()->required(), "Path to dot-file representing the "
                                                           "graph.")
                ("targets,t", po::value<std::string>()->required(), "Path to file specifying Target"
                                                                    " nodes.")
                ("out,o", po::value<std::string>()->required(), "Path to output file containing "
                                                                "distance for each node.")
                ("names,n", po::value<std::string>()->required(), "Path to file containing name for"
                                                                  " each node.")
                ("cg_distance,c", po::value<std::string>(), "Path to file containing call graph "
                                                            "distance.")
                ("cg_callsites,s", po::value<std::string>(), "Path to file containing mapping "
                                                             "between basic blocks and called "
                                                             "functions.")
                ;

        po::store(po::parse_command_line(argc, argv, desc), vm);
        if (vm.count("help")) {
            cout << desc << "\n";
            return 0;
        }
        po::notify(vm);
    }
    catch(exception& e) {
        cerr << "error: " << e.what() << "\n";
        return 1;
    }
    catch(...) {
        cerr << "Exception of unknown type!\n";
    }

    std::ifstream dot = open_file(vm["dot"].as<std::string>());
    cout << "Parsing " << vm["dot"].as<std::string>() << " ..\n";
    graph_t graph(0);
    bo::dynamic_properties dp(bo::ignore_other_properties);
    dp.property("node_id", get(&Vertex::name,  graph));
    dp.property("label",   get(&Vertex::label, graph));
    dp.property("shape",   get(&Vertex::shape, graph));
    dp.property("label",   get(&Edge::label,   graph));
    boost::ref_property_map<graph_t *, std::string> gname(get_property(graph, bo::graph_name));
    dp.property("label",    gname);

    if (!read_graphviz(dot, graph, dp)) {
        cerr << "Error while parsing " << vm["dot"].as<std::string>() << std::endl;
        return 1;
    }
    is_cg = get_property(graph, bo::graph_name).find("Call graph") != std::string::npos;
    cout << "Working on " << (is_cg ? "callgraph" : "control flow graph") << "\n";

    std::ifstream targets_stream = open_file(vm["targets"].as<std::string>());
    std::ifstream names = open_file(vm["names"].as<std::string>());
    std::vector<std::pair<vertex_desc, int>> targets;  // (vertex, weight) pairs
    unordered_map<std::string, double> cg_distance;
    unordered_map<std::string, double> bb_distance;
    unordered_map<std::string, int> bb_weights;  // Store BB weights

    if (is_cg) {
        targets = cg_calculation(graph, targets_stream);
    } else {
        if (not vm.count("cg_distance")) {
            cerr << "error: the required argument for option '--cg_distance' is missing\n";
            exit(1);
        }
        if (not vm.count("cg_callsites")) {
            cerr << "error: the required argument for option '--cg_callsites' is missing\n";
            exit(1);
        }
        std::ifstream cg_distance_stream = open_file(vm["cg_distance"].as<std::string>());
        std::ifstream cg_callsites_stream = open_file(vm["cg_callsites"].as<std::string>());

        std::vector<std::string> splits;
        bo::algorithm::split(splits, vm["dot"].as<std::string>(), bo::is_any_of("."));;
        std::string &caller = splits.end()[-2];
        cout << "Loading cg_distance for function '" << caller << "'..\n";
        targets = cfg_calculation(graph, targets_stream, cg_distance_stream,
                                  cg_callsites_stream, cg_distance, bb_distance, bb_weights);
    }

    cout << "Calculating dynamic weighted distance..\n";
    cout << "Formula: W_dynamic = W_static * S(t) * E(t) * D(t)\n";
    std::ofstream outstream(vm["out"].as<std::string>());
    for (std::string line; getline(names, line); ) {
        bo::trim(line);
        distance(graph, line, targets, outstream, bb_distance, bb_weights);
    }

    return 0;
}
