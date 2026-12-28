// Tests of the minimal example: an entity with one String field, written and read through the code
// that pdsc generates for minimal.pds.

#include "minimal/minimal_packing.h"
#include "minimal/minimal_pds.h"

#include "pds/Entity.h"
#include "pds/FolderStore.h"
#include "pds/ValidationReport.h"

#include <gtest/gtest.h>

#include <filesystem>
#include <random>
#include <string>

namespace
{
    // Gives each test an empty store in its own temporary folder, which is removed afterwards
    class MinimalTest : public testing::Test
    {
    protected:
        MinimalTest()
            : StoreFolder(MakeStoreFolder())
            , Store(StoreFolder)
        {
        }

        ~MinimalTest() override
        {
            std::filesystem::remove_all(StoreFolder);
        }

        // Writes an entity with the given name, and returns its hash
        pds::Hash WriteNamed(const std::string &Name)
        {
            minimal::NamedEdit Named;
            Named.Name() = Name;
            return Store.Write(Named);
        }

        std::filesystem::path StoreFolder;
        pds::FolderStore Store;

    private:
        static std::filesystem::path MakeStoreFolder()
        {
            std::random_device RandomDevice;
            const std::string FolderName = "pds_minimal_test_" + std::to_string(RandomDevice());
            return std::filesystem::temp_directory_path() / FolderName;
        }
    };
}

TEST_F(MinimalTest, WrittenEntityIsReadBackInPlace)
{
    const pds::Hash NamedHash = WriteNamed("Thing");

    const pds::Entity<minimal::Named> Loaded = Store.Read<minimal::Named>(NamedHash);

    EXPECT_EQ(Loaded.Root().Name(), "Thing");
}

TEST_F(MinimalTest, StoredEntityHasItsRequiredFields)
{
    const pds::Entity<minimal::Named> Loaded = Store.Read<minimal::Named>(WriteNamed("Thing"));

    pds::ValidationReport Report;
    minimal::Named::ValidateStored(Loaded.Root(), Report);

    EXPECT_TRUE(Report.IsValid());
}

TEST_F(MinimalTest, EmptyNameIsStoredAndReadBack)
{
    // An empty string is still stored, so the required field is present
    const pds::Entity<minimal::Named> Loaded = Store.Read<minimal::Named>(WriteNamed(""));

    pds::ValidationReport Report;
    minimal::Named::ValidateStored(Loaded.Root(), Report);

    EXPECT_TRUE(Report.IsValid());
    EXPECT_EQ(Loaded.Root().Name(), "");
}

TEST_F(MinimalTest, UnchangedCopyHasTheSameHash)
{
    const pds::Hash NamedHash = WriteNamed("Thing");
    const pds::Entity<minimal::Named> Loaded = Store.Read<minimal::Named>(NamedHash);

    const minimal::NamedEdit Copy(Loaded);

    EXPECT_EQ(Copy.Name(), "Thing");
    EXPECT_EQ(Store.Write(Copy), NamedHash);
}

TEST_F(MinimalTest, ChangedCopyHasANewHash)
{
    const pds::Hash NamedHash = WriteNamed("Thing");
    minimal::NamedEdit Copy(Store.Read<minimal::Named>(NamedHash));

    Copy.Name() = "Other thing";
    const pds::Hash CopyHash = Store.Write(Copy);

    EXPECT_NE(CopyHash, NamedHash);
    EXPECT_EQ(Store.Read<minimal::Named>(CopyHash).Root().Name(), "Other thing");
}

TEST_F(MinimalTest, ViewReadsEditableAndLockedEntities)
{
    minimal::NamedEdit Named;
    Named.Name() = "Thing";
    const pds::Entity<minimal::Named> Loaded = Store.Read<minimal::Named>(Store.Write(Named));

    const minimal::NamedView EditView(Named);
    const minimal::NamedView LockedView(Loaded.Root());

    EXPECT_EQ(EditView.Name(), "Thing");
    EXPECT_EQ(LockedView.Name(), "Thing");
}
