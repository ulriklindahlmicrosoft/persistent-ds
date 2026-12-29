#pragma once

// A GoogleTest fixture for the tests that pdsc generates. pdsc copies this file into the tests of
// every C++ library it generates, when it is run with --tests.

#include <pds/FolderStore.h>

#include <gtest/gtest.h>

#include <filesystem>
#include <random>
#include <string>

namespace pds
{
    /// @brief Gives each test an empty store in its own temporary folder, removed afterwards.
    class StoreTest : public ::testing::Test
    {
    protected:
        /// @brief Creates the store in a new temporary folder.
        StoreTest()
            : StoreFolder(MakeStoreFolder())
            , Store(StoreFolder)
        {
        }

        /// @brief Removes the folder of the store, and every entity in it.
        ~StoreTest() override
        {
            std::filesystem::remove_all(StoreFolder);
        }

        std::filesystem::path StoreFolder;
        FolderStore Store;

    private:
        // Returns a folder name that no other test uses
        static std::filesystem::path MakeStoreFolder()
        {
            std::random_device RandomDevice;
            const std::string FolderName = "pds_test_" + std::to_string(RandomDevice());
            return std::filesystem::temp_directory_path() / FolderName;
        }
    };
}
