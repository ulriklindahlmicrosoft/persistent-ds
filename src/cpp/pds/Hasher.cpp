#include "pds/Hasher.h"

#include "pds/Hash.h"

#include <stdexcept>
#include <string>

#ifdef PDS_WITH_XXHASH
#include <xxhash.h>
#endif

#ifdef PDS_WITH_BLAKE3
#include <blake3.h>
#endif

namespace pds
{
    // The state of each built-in algorithm. Only the one in Algorithm is used.
    struct Hasher::State
    {
        HashAlgorithm Algorithm = HashAlgorithm::Xxh3_128;

#ifdef PDS_WITH_XXHASH
        XXH3_state_t Xxh3State;
#endif

#ifdef PDS_WITH_BLAKE3
        blake3_hasher Blake3State;
#endif
    };

    Hasher::Hasher(HashAlgorithm Algorithm)
        : CurrentState(std::make_unique<State>())
    {
        CurrentState->Algorithm = Algorithm;

#ifdef PDS_WITH_XXHASH
        if (Algorithm == HashAlgorithm::Xxh3_128)
        {
            XXH3_INITSTATE(&CurrentState->Xxh3State);
            XXH3_128bits_reset(&CurrentState->Xxh3State);
            return;
        }
#endif

#ifdef PDS_WITH_BLAKE3
        if (Algorithm == HashAlgorithm::Blake3)
        {
            blake3_hasher_init(&CurrentState->Blake3State);
            return;
        }
#endif

        throw std::invalid_argument("The hash algorithm " + GetHashAlgorithmName(Algorithm)
                                    + " is not built in");
    }

    Hasher::~Hasher() = default;

    void Hasher::Update(std::span<const uint8_t> Bytes)
    {
#ifdef PDS_WITH_XXHASH
        if (CurrentState->Algorithm == HashAlgorithm::Xxh3_128)
        {
            XXH3_128bits_update(&CurrentState->Xxh3State, Bytes.data(), Bytes.size());
            return;
        }
#endif

#ifdef PDS_WITH_BLAKE3
        if (CurrentState->Algorithm == HashAlgorithm::Blake3)
        {
            blake3_hasher_update(&CurrentState->Blake3State, Bytes.data(), Bytes.size());
            return;
        }
#endif
    }

    Hash Hasher::Finish()
    {
#ifdef PDS_WITH_XXHASH
        if (CurrentState->Algorithm == HashAlgorithm::Xxh3_128)
        {
            // The canonical form stores the digest big-endian, the same on every platform
            XXH128_hash_t Value = XXH3_128bits_digest(&CurrentState->Xxh3State);
            XXH128_canonical_t Canonical;
            XXH128_canonicalFromHash(&Canonical, Value);
            return Hash::FromDigest(HashAlgorithm::Xxh3_128, Canonical.digest);
        }
#endif

#ifdef PDS_WITH_BLAKE3
        if (CurrentState->Algorithm == HashAlgorithm::Blake3)
        {
            uint8_t Digest[BLAKE3_OUT_LEN];
            blake3_hasher_finalize(&CurrentState->Blake3State, Digest, BLAKE3_OUT_LEN);
            return Hash::FromDigest(HashAlgorithm::Blake3, Digest);
        }
#endif

        return Hash();
    }
}
