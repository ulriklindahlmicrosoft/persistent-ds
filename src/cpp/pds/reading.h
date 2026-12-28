#pragma once

#include <flatbuffers/flatbuffers.h>

#include <string_view>

// Functions that generated code uses to read stored fields in place.

namespace pds
{
    /// @brief Returns a stored string, or an empty string if it is not stored.
    inline std::string_view ReadString(const flatbuffers::String *Stored)
    {
        return Stored ? Stored->string_view() : std::string_view();
    }
}
