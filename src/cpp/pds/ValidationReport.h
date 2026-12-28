#pragma once

#include <stdexcept>
#include <string>
#include <vector>

namespace pds
{
    /// @brief Collects the errors found while validating an entity.
    class ValidationReport
    {
    public:
        /// @brief Adds an error.
        void AddError(std::string Message);

        /// @brief Returns true if no errors were added.
        bool IsValid() const;

        /// @brief Returns all errors, in the order they were added.
        const std::vector<std::string> &Errors() const;

        /// @brief Throws a ValidationError with all errors, if there are any.
        void ThrowIfInvalid() const;

    private:
        std::vector<std::string> ErrorMessages;
    };

    /// @brief Thrown when an entity that is not valid is written.
    class ValidationError : public std::runtime_error
    {
    public:
        /// @brief Creates the error from a list of error messages.
        explicit ValidationError(std::vector<std::string> Errors);

        /// @brief Returns all error messages.
        const std::vector<std::string> &Errors() const;

    private:
        std::vector<std::string> ErrorMessages;
    };
}
