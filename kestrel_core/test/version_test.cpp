#include <catch2/catch_test_macros.hpp>

#include <string_view>

#include "kestrel/version.hpp"

TEST_CASE("version is the V0 placeholder", "[core][core_version]")
{
    REQUIRE(std::string_view{kestrel::version()} == "0.0.0");
}
