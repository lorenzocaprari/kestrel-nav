#include <string_view>

#include <gtest/gtest.h>

#include "kestrel_ros/version.hpp"

TEST(KestrelRos, VersionIsV0Placeholder)
{
    EXPECT_EQ(std::string_view{kestrel_ros::version()}, "0.0.0");
}
