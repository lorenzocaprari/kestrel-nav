#include <catch2/catch_test_macros.hpp>

#include <string_view>

#include "kestrel_eval/version.hpp"

TEST_CASE("eval version is the V0 placeholder", "[eval][eval_version]")
{
    REQUIRE(std::string_view{kestrel_eval::version()} == "0.0.0");
}
