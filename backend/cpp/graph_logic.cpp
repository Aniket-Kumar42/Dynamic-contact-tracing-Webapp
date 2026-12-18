#include <algorithm>
#include <iostream>
#include <queue>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

#include "json.hpp"

using json = nlohmann::json;

struct UserNode {
    std::string id;
    std::string name;
    int age = 0;
    std::string location;
    std::string status = "healthy";  // healthy | exposed | infected
    std::vector<std::string> contacts;
};

static std::unordered_map<std::string, UserNode> parse_users(const json& req) {
    std::unordered_map<std::string, UserNode> users;
    if (!req.contains("users") || !req["users"].is_object()) {
        return users;
    }

    for (const auto& [uid, data] : req["users"].items()) {
        UserNode u;
        u.id = uid;
        u.name = data.value("name", "");
        u.age = data.value("age", 0);
        u.location = data.value("location", "");
        u.status = data.value("status", "healthy");
        if (data.contains("contacts") && data["contacts"].is_array()) {
            u.contacts = data["contacts"].get<std::vector<std::string>>();
        }
        users[uid] = std::move(u);
    }
    return users;
}

static bool has_infected_neighbor(
    const std::string& uid,
    const std::unordered_map<std::string, UserNode>& users,
    const std::string& exclude_id = ""
) {
    auto it = users.find(uid);
    if (it == users.end()) return false;

    for (const auto& cid : it->second.contacts) {
        if (!exclude_id.empty() && cid == exclude_id) continue;
        auto cit = users.find(cid);
        if (cit != users.end() && cit->second.status == "infected") {
            return true;
        }
    }
    return false;
}

static json handle_mark_infected(
    const json& req,
    std::unordered_map<std::string, UserNode>& users
) {
    std::string id = req.value("id", "");
    if (id.empty() || !users.count(id)) {
        return {{"status", "error"}, {"msg", "User not found"}};
    }

    json status_updates = json::object();

    if (users[id].status != "infected") {
        users[id].status = "infected";
        status_updates[id] = "infected";
    }

    // Mark direct healthy contacts as exposed (preserve already-infected contacts)
    for (const auto& cid : users[id].contacts) {
        auto cit = users.find(cid);
        if (cit != users.end() && cit->second.status != "infected") {
            if (cit->second.status != "exposed") {
                cit->second.status = "exposed";
                status_updates[cid] = "exposed";
            }
        }
    }

    return {
        {"status", "ok"},
        {"user_status", users[id].status},
        {"status_updates", status_updates}
    };
}

static json handle_unmark_infected(
    const json& req,
    std::unordered_map<std::string, UserNode>& users
) {
    std::string id = req.value("id", "");
    if (id.empty() || !users.count(id)) {
        return {{"status", "error"}, {"msg", "User not found"}};
    }

    json status_updates = json::object();

    // Update target user: exposed if they still have an infected contact, else healthy
    std::string new_self_status = has_infected_neighbor(id, users) ? "exposed" : "healthy";
    if (users[id].status != new_self_status) {
        users[id].status = new_self_status;
        status_updates[id] = new_self_status;
    }

    // Re-evaluate direct exposed contacts: revert to healthy only if no other infected contacts remain
    for (const auto& cid : users[id].contacts) {
        auto cit = users.find(cid);
        if (cit != users.end() && cit->second.status == "exposed") {
            if (!has_infected_neighbor(cid, users, id)) {
                cit->second.status = "healthy";
                status_updates[cid] = "healthy";
            }
        }
    }

    return {
        {"status", "ok"},
        {"user_status", new_self_status},
        {"status_updates", status_updates}
    };
}

static json handle_recompute_exposure(
    const json& req,
    std::unordered_map<std::string, UserNode>& users
) {
    std::vector<std::string> targets;
    if (req.contains("ids") && req["ids"].is_array()) {
        targets = req["ids"].get<std::vector<std::string>>();
    } else {
        for (const auto& [uid, _] : users) {
            targets.push_back(uid);
        }
    }

    json status_updates = json::object();
    for (const auto& uid : targets) {
        auto it = users.find(uid);
        if (it == users.end()) continue;
        if (it->second.status == "infected") continue;

        std::string expected = has_infected_neighbor(uid, users) ? "exposed" : "healthy";
        if (it->second.status != expected) {
            it->second.status = expected;
            status_updates[uid] = expected;
        }
    }

    return {
        {"status", "ok"},
        {"status_updates", status_updates}
    };
}

static json handle_get_exposure_graph(
    const json& req,
    const std::unordered_map<std::string, UserNode>& users
) {
    std::string root_id = req.value("id", "");
    if (root_id.empty() || !users.count(root_id)) {
        return {{"status", "error"}, {"msg", "User not found"}};
    }

    int max_depth = std::max(1, req.value("max_depth", 2));

    json graph = json::object();
    std::queue<std::pair<std::string, int>> q;
    std::set<std::string> visited;

    q.push({root_id, 0});
    visited.insert(root_id);

    int infected_l1 = 0;
    int infected_l2 = 0;
    int exposed_l1 = 0;

    while (!q.empty()) {
        auto [uid, level] = q.front();
        q.pop();

        auto it = users.find(uid);
        if (it == users.end()) continue;
        const UserNode& node = it->second;

        graph[uid] = {
            {"name", node.name},
            {"age", node.age},
            {"location", node.location},
            {"status", node.status},
            {"level", level},
            {"contacts", node.contacts}
        };

        if (level == 1) {
            if (node.status == "infected") infected_l1++;
            else if (node.status == "exposed") exposed_l1++;
        } else if (level >= 2) {
            if (node.status == "infected") infected_l2++;
        }

        if (level < max_depth) {
            for (const auto& cid : node.contacts) {
                if (users.count(cid) && !visited.count(cid)) {
                    visited.insert(cid);
                    q.push({cid, level + 1});
                }
            }
        }
    }

    std::string self_status = users.at(root_id).status;
    std::string risk_level = "low";
    if (self_status == "infected" || self_status == "exposed" || infected_l1 > 0) {
        risk_level = "high";
    } else if (infected_l2 > 0 || exposed_l1 > 0) {
        risk_level = "medium";
    }

    return {
        {"status", "ok"},
        {"graph", graph},
        {"risk_summary", {
            {"risk_level", risk_level},
            {"total_nodes", static_cast<int>(graph.size())},
            {"direct_infected_contacts", infected_l1},
            {"direct_exposed_contacts", exposed_l1},
            {"secondary_infected_contacts", infected_l2}
        }}
    };
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    std::string input;
    std::string line;
    while (std::getline(std::cin, line)) {
        input += line;
    }

    if (input.empty()) {
        std::cout << json({{"status", "error"}, {"msg", "Empty input"}}).dump() << '\n';
        return 0;
    }

    json request;
    try {
        request = json::parse(input);
    } catch (const std::exception& e) {
        std::cout << json({{"status", "error"}, {"msg", std::string("Invalid JSON: ") + e.what()}}).dump() << '\n';
        return 0;
    }

    auto users = parse_users(request);
    std::string command = request.value("command", "");

    json response;
    if (command == "mark_infected") {
        response = handle_mark_infected(request, users);
    } else if (command == "unmark_infected") {
        response = handle_unmark_infected(request, users);
    } else if (command == "recompute_exposure") {
        response = handle_recompute_exposure(request, users);
    } else if (command == "get_exposure_graph") {
        response = handle_get_exposure_graph(request, users);
    } else {
        response = {{"status", "error"}, {"msg", "Unknown command: " + command}};
    }

    std::cout << response.dump() << '\n';
    return 0;
}
