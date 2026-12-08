#pragma once

/// Global keyframe / detection id: {uint16 drone, uint48 seq} packed in a uint64 as
/// (drone << 48) | seq. Printed as "d<drone>:kf<seq>", e.g. "d1:kf412".
///
/// Drone 0 is accepted as an ordinary numeric value. The conventions never assign it (a
/// single-drone setup is d1), but the id layer does not police fleet policy; that belongs to
/// whoever allocates drone numbers.
///
/// Everything here is pure value logic: no exceptions, no clock, no global state, no allocation.

#include <compare>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string_view>

namespace kestrel
{

inline constexpr unsigned KeyframeSeqBits = 48U;
inline constexpr std::uint64_t KeyframeSeqMask = (std::uint64_t{1} << KeyframeSeqBits) - 1U;
/// Largest sequence number that fits (2^48 - 1).
inline constexpr std::uint64_t KeyframeSeqMax = KeyframeSeqMask;
/// Longest text form: "d65535:kf281474976710655".
inline constexpr std::size_t KeyframeIdMaxTextSize = 24;

enum class KeyframeIdError : std::uint8_t
{
    SeqOutOfRange,  ///< seq does not fit in 48 bits (or a parsed number overflowed).
    BufferTooSmall, ///< Output span cannot hold the formatted text.
    Malformed,      ///< Text is not of the form "d<uint16>:kf<seq>".
};

/// Minimal value-or-error result for the id helpers.
///
/// Precondition: value() and operator* may be called only when has_value() is true, and
/// error() only when has_value() is false.
template <typename T>
class [[nodiscard]] KeyframeIdResult
{
  public:
    [[nodiscard]] static constexpr KeyframeIdResult success(T value) noexcept
    {
        KeyframeIdResult result;
        result.value_ = value;
        result.ok_ = true;
        return result;
    }

    [[nodiscard]] static constexpr KeyframeIdResult failure(KeyframeIdError error) noexcept
    {
        KeyframeIdResult result;
        result.error_ = error;
        result.ok_ = false;
        return result;
    }

    [[nodiscard]] constexpr bool has_value() const noexcept
    {
        return ok_;
    }

    [[nodiscard]] constexpr explicit operator bool() const noexcept
    {
        return ok_;
    }

    [[nodiscard]] constexpr T const& value() const& noexcept
    {
        return value_;
    }

    [[nodiscard]] constexpr T const& operator*() const& noexcept
    {
        return value_;
    }

    [[nodiscard]] constexpr T const* operator->() const noexcept
    {
        return &value_;
    }

    [[nodiscard]] constexpr KeyframeIdError error() const noexcept
    {
        return error_;
    }

  private:
    constexpr KeyframeIdResult() noexcept = default;

    T value_{};
    KeyframeIdError error_{KeyframeIdError::SeqOutOfRange};
    bool ok_{false};
};

class KeyframeId
{
  public:
    /// Default id is packed value 0 ("d0:kf0").
    constexpr KeyframeId() noexcept = default;

    /// Packs (drone, seq). Rejects seq > KeyframeSeqMax instead of truncating.
    [[nodiscard]] static constexpr KeyframeIdResult<KeyframeId> pack(std::uint16_t drone,
                                                                     std::uint64_t seq) noexcept
    {
        if (seq > KeyframeSeqMax)
        {
            return KeyframeIdResult<KeyframeId>::failure(KeyframeIdError::SeqOutOfRange);
        }
        return KeyframeIdResult<KeyframeId>::success(
            KeyframeId{(static_cast<std::uint64_t>(drone) << KeyframeSeqBits) | seq});
    }

    /// Wraps an already packed value (e.g. from KeyframeId.msg). Every uint64 is valid.
    [[nodiscard]] static constexpr KeyframeId from_packed(std::uint64_t packed) noexcept
    {
        return KeyframeId{packed};
    }

    [[nodiscard]] constexpr std::uint16_t drone() const noexcept
    {
        return static_cast<std::uint16_t>(value_ >> KeyframeSeqBits);
    }

    [[nodiscard]] constexpr std::uint64_t seq() const noexcept
    {
        return value_ & KeyframeSeqMask;
    }

    [[nodiscard]] constexpr std::uint64_t packed() const noexcept
    {
        return value_;
    }

    /// Ordering is by packed value: drone first, then seq.
    friend constexpr auto operator<=>(KeyframeId, KeyframeId) noexcept = default;

  private:
    explicit constexpr KeyframeId(std::uint64_t value) noexcept : value_{value} {}

    std::uint64_t value_{0};
};

namespace detail
{

inline constexpr std::uint64_t DecimalBase = 10;
inline constexpr std::string_view KeyframeInfix = ":kf";

[[nodiscard]] constexpr std::size_t decimal_digits(std::uint64_t value) noexcept
{
    std::size_t digits = 1;
    while (value >= DecimalBase)
    {
        value /= DecimalBase;
        ++digits;
    }
    return digits;
}

/// Writes `value` in decimal at out[pos...]. Caller guarantees room.
constexpr void write_decimal(std::span<char> out, std::size_t pos, std::uint64_t value) noexcept
{
    for (std::size_t i = decimal_digits(value); i > 0; --i)
    {
        out[pos + i - 1] = static_cast<char>('0' + static_cast<int>(value % DecimalBase));
        value /= DecimalBase;
    }
}

/// Parses a non-empty run of ASCII digits (no sign, no whitespace) into [0, max].
/// Precondition: max >= 9 (true for every caller: UINT16_MAX and KeyframeSeqMax).
[[nodiscard]] constexpr KeyframeIdResult<std::uint64_t> parse_decimal(std::string_view text,
                                                                      std::uint64_t max) noexcept
{
    if (text.empty())
    {
        return KeyframeIdResult<std::uint64_t>::failure(KeyframeIdError::Malformed);
    }
    std::uint64_t value = 0;
    for (char const c : text)
    {
        if (c < '0' || c > '9')
        {
            return KeyframeIdResult<std::uint64_t>::failure(KeyframeIdError::Malformed);
        }
        auto const digit = static_cast<std::uint64_t>(c - '0');
        // value * 10 + digit <= max, rearranged to avoid overflow.
        if (value > (max - digit) / DecimalBase)
        {
            return KeyframeIdResult<std::uint64_t>::failure(KeyframeIdError::SeqOutOfRange);
        }
        value = value * DecimalBase + digit;
    }
    return KeyframeIdResult<std::uint64_t>::success(value);
}

} // namespace detail

/// Writes "d<drone>:kf<seq>" (no terminator) into `out`; returns the number of chars written.
/// Fails with BufferTooSmall (nothing written) if it does not fit; KeyframeIdMaxTextSize always
/// suffices.
[[nodiscard]] constexpr KeyframeIdResult<std::size_t>
format_keyframe_id(KeyframeId id, std::span<char> out) noexcept
{
    std::size_t const drone_digits = detail::decimal_digits(id.drone());
    std::size_t const seq_digits = detail::decimal_digits(id.seq());
    std::size_t const total = 1 + drone_digits + detail::KeyframeInfix.size() + seq_digits;
    if (out.size() < total)
    {
        return KeyframeIdResult<std::size_t>::failure(KeyframeIdError::BufferTooSmall);
    }
    std::size_t pos = 0;
    out[pos++] = 'd';
    detail::write_decimal(out, pos, id.drone());
    pos += drone_digits;
    for (char const c : detail::KeyframeInfix)
    {
        out[pos++] = c;
    }
    detail::write_decimal(out, pos, id.seq());
    return KeyframeIdResult<std::size_t>::success(total);
}

/// Parses "d<drone>:kf<seq>" (decimal, no sign, no whitespace, leading zeros tolerated).
/// Malformed text gives Malformed; numbers that do not fit give SeqOutOfRange.
[[nodiscard]] constexpr KeyframeIdResult<KeyframeId>
parse_keyframe_id(std::string_view text) noexcept
{
    if (text.empty() || text.front() != 'd')
    {
        return KeyframeIdResult<KeyframeId>::failure(KeyframeIdError::Malformed);
    }
    text.remove_prefix(1);
    auto const sep = text.find(detail::KeyframeInfix);
    if (sep == std::string_view::npos)
    {
        return KeyframeIdResult<KeyframeId>::failure(KeyframeIdError::Malformed);
    }
    auto const drone = detail::parse_decimal(text.substr(0, sep), UINT16_MAX);
    if (!drone)
    {
        return KeyframeIdResult<KeyframeId>::failure(drone.error());
    }
    auto const seq =
        detail::parse_decimal(text.substr(sep + detail::KeyframeInfix.size()), KeyframeSeqMax);
    if (!seq)
    {
        return KeyframeIdResult<KeyframeId>::failure(seq.error());
    }
    return KeyframeId::pack(static_cast<std::uint16_t>(drone.value()), seq.value());
}

} // namespace kestrel
