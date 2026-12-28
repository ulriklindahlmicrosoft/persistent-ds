#include "pds/ValidationReport.h"

namespace
{
    // Joins the messages into one text, one message per line
    std::string JoinLines(const std::vector<std::string> &Messages)
    {
        std::string Text = "The entity is not valid:";
        for (const std::string &Message : Messages)
        {
            Text += "\n" + Message;
        }
        return Text;
    }
}

namespace pds
{
    void ValidationReport::AddError(std::string Message)
    {
        ErrorMessages.push_back(std::move(Message));
    }

    bool ValidationReport::IsValid() const
    {
        return ErrorMessages.empty();
    }

    const std::vector<std::string> &ValidationReport::Errors() const
    {
        return ErrorMessages;
    }

    void ValidationReport::ThrowIfInvalid() const
    {
        if (!IsValid())
        {
            throw ValidationError(ErrorMessages);
        }
    }

    ValidationError::ValidationError(std::vector<std::string> Errors)
        : std::runtime_error(JoinLines(Errors))
        , ErrorMessages(std::move(Errors))
    {
    }

    const std::vector<std::string> &ValidationError::Errors() const
    {
        return ErrorMessages;
    }
}
