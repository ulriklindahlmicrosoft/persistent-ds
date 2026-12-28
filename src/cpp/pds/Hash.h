#pragma once

#include <compare>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace pds
{
    /// @brief Hash algorithms that pds can use for entity hashes.
    enum class HashAlgorithm
    {
        Xxh3_128,
        Blake3,
    };

    /// @brief Returns the name of an algorithm, for example "xxh3-128".
    std::string GetHashAlgorithmName(HashAlgorithm Algorithm);

    /// @brief Returns true if the algorithm is built in, with PDS_WITH_XXHASH or PDS_WITH_BLAKE3.
    bool IsHashAlgorithmBuiltIn(HashAlgorithm Algorithm);

    /// @brief Returns the algorithm used when none is chosen: xxh3-128 if it is built in.
    HashAlgorithm GetDefaultHashAlgorithm();

    /// @brief The hash of an entity, stored as a multihash: algorithm code, digest length, digest.
    class Hash
    {
    public:
        /// @brief Creates an empty hash.
        Hash() = default;

        /// @brief Creates a hash from the digest of an algorithm.
        /// @details Throws std::invalid_argument if the digest has the wrong length.
        static Hash FromDigest(HashAlgorithm Algorithm, std::span<const uint8_t> Digest);

        /// @brief Creates a hash from multihash bytes.
        /// @details Throws std::invalid_argument if the bytes are not a multihash of a known algorithm.
        static Hash FromMultihash(std::span<const uint8_t> Multihash);

        /// @brief Returns true if the hash is empty.
        bool IsEmpty() const;

        /// @brief Returns the algorithm of the hash.
        HashAlgorithm Algorithm() const;

        /// @brief Returns the digest, without the algorithm code and length.
        std::span<const uint8_t> Digest() const;

        /// @brief Returns the whole multihash, as it is stored.
        std::span<const uint8_t> Multihash() const;

        /// @brief Returns the digest as lower case hex.
        std::string DigestHex() const;

        /// @brief Returns the text form, for example "xxh3-128:06b05ab6733a618578af5f94892f3950".
        std::string ToString() const;

        /// @brief Compares hashes by their multihash bytes.
        bool operator==(const Hash &Other) const;

        /// @brief Sorts hashes by their multihash bytes.
        std::strong_ordering operator<=>(const Hash &Other) const;

    private:
        HashAlgorithm AlgorithmValue = HashAlgorithm::Xxh3_128;
        size_t DigestStart = 0;
        std::vector<uint8_t> Bytes;
    };
}
