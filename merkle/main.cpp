#include <bitcoin/system.hpp>

#include <algorithm>
#include <initializer_list>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Hash = bc::hash_digest;

Hash read_txid(const std::string& text) {
    Hash hash;
    if (text.size() != 64 || !bc::decode_hash(hash, text)) {
        throw std::invalid_argument("txid must contain exactly 64 hexadecimal characters");
    }
    return hash;  // decode_hash converts RPC display order to internal byte order.
}

Hash parent(const Hash& left, const Hash& right) {
    bc::data_chunk bytes(left.begin(), left.end());
    bytes.insert(bytes.end(), right.begin(), right.end());
    return bc::bitcoin_hash(bytes);
}

Hash merkle_root(std::vector<Hash> level) {
    if (level.empty()) {
        throw std::invalid_argument("a block must have at least its coinbase transaction");
    }
    while (level.size() > 1) {
        if (level.size() % 2 == 1) {
            level.push_back(level.back());
        }
        std::vector<Hash> next;
        for (std::size_t i = 0; i < level.size(); i += 2) {
            next.push_back(parent(level[i], level[i + 1]));
        }
        level.swap(next);
    }
    return level.front();
}

const std::vector<std::string> block_100000 = {
    "8c14f0db3df150123e6f3dbbf30f8b955a8249b62ac1d1ff16284aefa3d06d87",
    "fff2525b8931402dd09222c50775608f75787bd2b87e56995a7bdd30f79702c4",
    "6359f0868171b1d194cbee1af2f16ea598ae8fad666d9b012c8ed2b79a236ec4",
    "e9a66845e05d5abc0ad04ec80f774a7e585c6e8db975962d069a522137b80c1d"
};
const std::string expected_root = "f3e94742aca4b5ef85488dc37c06c3282295ffec960994b2c0d5ac2a25a95766";

std::string root_for(const std::vector<std::string>& txids) {
    std::vector<Hash> hashes;
    for (const auto& txid : txids) {
        hashes.push_back(read_txid(txid));
    }
    return bc::encode_hash(merkle_root(hashes));
}

bool rejects(const std::vector<std::string>& txids) {
    try {
        root_for(txids);
        return false;
    } catch (const std::invalid_argument&) {
        return true;
    }
}

int run_tests() {
    const auto a = read_txid(block_100000[0]);
    const auto b = read_txid(block_100000[1]);
    const auto c = read_txid(block_100000[2]);
    const auto d = read_txid(block_100000[3]);
    const auto e = read_txid(std::string(64, '5'));
    const auto ab = parent(a, b);
    const auto ee = parent(e, e);

    auto changed = block_100000;
    changed[0][0] = '0';
    auto swapped = block_100000;
    std::swap(swapped[0], swapped[1]);
    std::vector<std::string> wrong_order;
    for (const auto& txid : block_100000) {
        auto bytes = read_txid(txid);
        std::reverse(bytes.begin(), bytes.end());
        wrong_order.push_back(bc::encode_hash(bytes));
    }

    const std::initializer_list<std::pair<const char*, bool>> checks = {
        {"historical block 100000", root_for(block_100000) == expected_root},
        {"one leaf", merkle_root({a}) == a},
        {"two leaves", merkle_root({a, b}) == ab},
        {"three leaves", merkle_root({a, b, c}) == parent(ab, parent(c, c))},
        {"five leaves", merkle_root({a, b, c, d, e}) == parent(parent(ab, parent(c, d)), parent(ee, ee))},
        {"empty list", rejects({})},
        {"short hex", rejects({std::string(63, 'a')})},
        {"invalid hex", rejects({std::string(64, 'z')})},
        {"modified leaf", root_for(changed) != expected_root},
        {"swapped leaves", root_for(swapped) != expected_root},
        {"wrong byte order", root_for(wrong_order) != expected_root}
    };
    int failures = 0;
    for (const auto& check : checks) {
        std::cout << (check.second ? "PASS " : "FAIL ") << check.first << '\n';
        failures += !check.second;
    }
    return failures == 0 ? 0 : 1;
}

int main(int argc, char* argv[]) {
    try {
        if (argc == 2 && std::string(argv[1]) == "--test") {
            return run_tests();
        }
        if (argc == 1) {
            const auto actual = root_for(block_100000);
            std::cout << "Block 100000 root: " << actual << '\n'
                      << "Expected root:     " << expected_root << '\n';
            return actual == expected_root ? 0 : 1;
        }
        std::cout << root_for(std::vector<std::string>(argv + 1, argv + argc)) << '\n';
        return 0;
    } catch (const std::invalid_argument& error) {
        std::cerr << "Error: " << error.what() << '\n';
        return 1;
    }
}
