#include "pds/validation.h"

#include "pds/ValidationReport.h"

#include <string>

namespace pds
{
    void ValidateStored(bool IsStored, std::string_view Name, ValidationReport &Report)
    {
        if (!IsStored)
        {
            Report.AddError(std::string(Name) + " must be stored");
        }
    }
}
