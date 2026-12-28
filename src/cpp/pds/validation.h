#pragma once

#include "pds/fwd.h"

#include <string_view>

// Validation rules that generated code combines for each entity type.

namespace pds
{
    /// @brief Adds an error if a field that must be stored is not.
    void ValidateStored(bool IsStored, std::string_view Name, ValidationReport &Report);
}
