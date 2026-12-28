#pragma once

#include "pds/fwd.h"

#include <cstdint>
#include <memory>
#include <span>

namespace pds
{
    /// @brief Computes a hash over bytes that are given in parts.
    class Hasher
    {
    public:
        /// @brief Starts a new hash.
        /// @details Throws std::invalid_argument if the algorithm is not built in.
        explicit Hasher(HashAlgorithm Algorithm);

        ~Hasher();

        /// @brief Adds bytes to the hash.
        void Update(std::span<const uint8_t> Bytes);

        /// @brief Returns the hash of all bytes added so far.
        Hash Finish();

    private:
        struct State;
        std::unique_ptr<State> CurrentState;
    };
}
