#include <catch2/catch_test_macros.hpp>

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

#include "kestrel/keyframe_id.hpp"

using kestrel::KeyframeId;
using kestrel::KeyframeIdError;

namespace
{

constexpr std::uint64_t Two48 = std::uint64_t{1} << 48U;

std::string text_of(KeyframeId id)
{
    std::array<char, kestrel::KeyframeIdMaxTextSize> buf{};
    auto const n = kestrel::format_keyframe_id(id, buf);
    REQUIRE(n.has_value());
    return {buf.data(), *n};
}

// Shifts of uint8_t, not memcpy and not char: host endianness and char
// signedness (x86 signed, ARM unsigned) must not change the packed word.
[[nodiscard]] constexpr std::array<std::uint8_t, 8> to_u8_bytes(std::uint64_t packed) noexcept
{
    return {
        static_cast<std::uint8_t>((packed >> 56U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 48U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 40U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 32U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 24U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 16U) & 0xFFU),
        static_cast<std::uint8_t>((packed >> 8U) & 0xFFU),
        static_cast<std::uint8_t>(packed & 0xFFU),
    };
}

[[nodiscard]] constexpr std::uint64_t from_u8_bytes(std::array<std::uint8_t, 8> bytes) noexcept
{
    std::uint64_t value = 0;
    for (std::uint8_t const byte : bytes)
    {
        value = (value << 8U) | byte;
    }
    return value;
}

} // namespace

TEST_CASE("pack and unpack round trip", "[core][keyframe_id][keyframe_id_pack]")
{
    auto const id = KeyframeId::pack(1, 412);
    REQUIRE(id.has_value());
    CHECK(id->drone() == 1);
    CHECK(id->seq() == 412);
    CHECK(KeyframeId::from_packed(id->packed()) == *id);
}

TEST_CASE("bit layout is (drone << 48) | seq", "[core][keyframe_id][keyframe_id_pack]")
{
    auto const id = KeyframeId::pack(0x1234, 0xABCDEF012345);
    REQUIRE(id.has_value());
    CHECK(id->packed() == ((std::uint64_t{0x1234} << 48U) | std::uint64_t{0xABCDEF012345}));
    CHECK(KeyframeId::pack(1, 0).value().packed() == Two48);
}

TEST_CASE("boundary values", "[core][keyframe_id][keyframe_id_pack]")
{
    auto const id = KeyframeId::pack(0xFFFF, Two48 - 1U);
    REQUIRE(id.has_value());
    CHECK(id->drone() == 0xFFFF);
    CHECK(id->seq() == Two48 - 1U);
    CHECK(id->packed() == UINT64_MAX);

    auto const zero = KeyframeId::pack(0, 0);
    REQUIRE(zero.has_value());
    CHECK(zero->packed() == 0);
    CHECK(*zero == KeyframeId{});
}

TEST_CASE("seq overflow is rejected, not truncated", "[core][keyframe_id][keyframe_id_overflow]")
{
    auto const over = KeyframeId::pack(1, Two48);
    REQUIRE_FALSE(over.has_value());
    CHECK(over.error() == KeyframeIdError::SeqOutOfRange);
    CHECK_FALSE(KeyframeId::pack(1, UINT64_MAX).has_value());
}

TEST_CASE("every packed value is valid", "[core][keyframe_id][keyframe_id_pack]")
{
    auto const id = KeyframeId::from_packed(UINT64_MAX);
    CHECK(id.drone() == 0xFFFF);
    CHECK(id.seq() == kestrel::KeyframeSeqMax);
}

TEST_CASE("usable in constant expressions", "[core][keyframe_id][keyframe_id_pack]")
{
    constexpr auto id = KeyframeId::from_packed((std::uint64_t{2} << 48U) | 7U);
    static_assert(id.drone() == 2);
    static_assert(id.seq() == 7);
    static_assert(KeyframeId::pack(2, 7).value() == id);
    SUCCEED();
}

TEST_CASE("equality and ordering follow packed value", "[core][keyframe_id][keyframe_id_order]")
{
    auto const a = KeyframeId::pack(1, 5).value();
    auto const b = KeyframeId::pack(1, 6).value();
    auto const c = KeyframeId::pack(2, 0).value();
    CHECK(a == a);
    CHECK(a != b);
    CHECK(a < b);
    CHECK(b < c);
    CHECK(c > a);
    CHECK(a <= a);
}

TEST_CASE("formatting", "[core][keyframe_id][keyframe_id_format]")
{
    CHECK(text_of(KeyframeId::pack(1, 412).value()) == "d1:kf412");
    CHECK(text_of(KeyframeId{}) == "d0:kf0");
    CHECK(text_of(KeyframeId::from_packed(UINT64_MAX)) == "d65535:kf281474976710655");
    CHECK(text_of(KeyframeId::from_packed(UINT64_MAX)).size() == kestrel::KeyframeIdMaxTextSize);
}

TEST_CASE("formatting into a too-small buffer fails cleanly",
          "[core][keyframe_id][keyframe_id_format]")
{
    std::array<char, 7> small{};
    auto const r = kestrel::format_keyframe_id(KeyframeId::pack(1, 412).value(), small);
    REQUIRE_FALSE(r.has_value());
    CHECK(r.error() == KeyframeIdError::BufferTooSmall);

    std::array<char, 8> exact{};
    auto const ok = kestrel::format_keyframe_id(KeyframeId::pack(1, 412).value(), exact);
    REQUIRE(ok.has_value());
    CHECK(*ok == 8);
}

TEST_CASE("parsing", "[core][keyframe_id][keyframe_id_parse]")
{
    CHECK(kestrel::parse_keyframe_id("d1:kf412").value() == KeyframeId::pack(1, 412).value());
    CHECK(kestrel::parse_keyframe_id("d0:kf0").value() == KeyframeId{});
    CHECK(kestrel::parse_keyframe_id("d65535:kf281474976710655").value().packed() == UINT64_MAX);

    constexpr std::array<std::string_view, 12> malformed{
        "",      "d",       "d1",      "d1:kf",   "d:kf1",      "1:kf1",
        "d1:k1", "d1:kf-1", "d1:kf1x", "d 1:kf1", "d1:kf1:kf2", " d1:kf1"};
    for (auto const bad : malformed)
    {
        INFO(bad);
        auto const r = kestrel::parse_keyframe_id(bad);
        REQUIRE_FALSE(r.has_value());
        CHECK(r.error() == KeyframeIdError::Malformed);
    }
}

TEST_CASE("parsing rejects numbers that do not fit",
          "[core][keyframe_id][keyframe_id_parse][keyframe_id_overflow]")
{
    constexpr std::array<std::string_view, 3> too_big{"d65536:kf1", "d1:kf281474976710656",
                                                      "d1:kf99999999999999999999999"};
    for (auto const big : too_big)
    {
        INFO(big);
        auto const r = kestrel::parse_keyframe_id(big);
        REQUIRE_FALSE(r.has_value());
        CHECK(r.error() == KeyframeIdError::SeqOutOfRange);
    }
}

TEST_CASE("format then parse round trips",
          "[core][keyframe_id][keyframe_id_parse][keyframe_id_format]")
{
    constexpr std::array<std::uint64_t, 4> values{0, 1, (std::uint64_t{3} << 48U) | 99U,
                                                  UINT64_MAX};
    for (auto const packed : values)
    {
        auto const id = KeyframeId::from_packed(packed);
        CHECK(kestrel::parse_keyframe_id(text_of(id)).value() == id);
    }
}

TEST_CASE("packing is shifts, so it does not depend on host endianness",
          "[core][keyframe_id][keyframe_id_endianness]")
{
    constexpr std::uint16_t drone = 0x80FF;
    constexpr std::uint64_t seq = 0x80ABCDEF0123ULL;
    constexpr auto id = KeyframeId::pack(drone, seq);
    static_assert(id.has_value());
    static_assert(id->packed() == ((std::uint64_t{drone} << kestrel::KeyframeSeqBits) | seq));
    static_assert(id->drone() == drone);
    static_assert(id->seq() == seq);
    static_assert(from_u8_bytes(to_u8_bytes(id->packed())) == id->packed());
    CHECK(KeyframeId::from_packed(from_u8_bytes(to_u8_bytes(id->packed()))) == *id);
}

TEST_CASE("byte round trip uses uint8_t, not plain char",
          "[core][keyframe_id][keyframe_id_endianness]")
{
    // 0x80 as signed char is negative. Promoting that to uint64_t sign-extends
    // on every ABI; plain char would do the same only where char is signed.
    constexpr auto signed_high = static_cast<signed char>(0x80);
    static_assert(static_cast<std::uint64_t>(signed_high) != 0x80U);
    static_assert(std::uint64_t{static_cast<std::uint8_t>(signed_high)} == 0x80U);

    constexpr auto id = KeyframeId::pack(0x80FF, 0x80ABCDEF0123ULL);
    static_assert(id.has_value());
    constexpr auto bytes = to_u8_bytes(id->packed());
    static_assert(bytes[0] == 0x80);
    static_assert(from_u8_bytes(bytes) == id->packed());
    CHECK(KeyframeId::from_packed(from_u8_bytes(bytes)).drone() == 0x80FF);
    CHECK(KeyframeId::from_packed(from_u8_bytes(bytes)).seq() == 0x80ABCDEF0123ULL);
}
