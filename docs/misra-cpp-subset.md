# MISRA C++:2023 subset for `kestrel_core`

[ADR 0026](adr/0026-certifiability-and-supply-chain.md) asks for MISRA C++:2023, or a documented subset enforced through clang-tidy and review, for `kestrel_core`. This page is that subset. Deviations are recorded in [misra-deviations.md](misra-deviations.md). The overall assurance approach is in [assurance.md](assurance.md).

The rule titles below are short paraphrases, not the standard's wording. The rule numbers were written down without access to the licensed text: check each number against your copy of MISRA C++:2023 before citing this page outside the repository.

## Scope

- Applies to `kestrel_core/` (headers, sources, tests). The same clang-tidy run also covers `kestrel_eval/`, but the subset is not a requirement there.
- Not part of this subset: the hot-path allocation, exception and threading rules. Those are project rules with their own enforcement (`AGENTS.md` section 4, rules 2, 3 and 5, and the allocation audit).
- The subset is a starting point. Widening it, or applying the full rule set to the safety-critical checker, is a later decision under ADR 0026.

## How rules are enforced

- **clang-tidy**: the check runs in the `lint` CI job (`clang-tidy-18`, `WarningsAsErrors: '*'`). Every check named in the table is enabled by the current `.clang-tidy` and the tree passes it. Compiler warnings (`-Wall -Wextra -Wpedantic -Werror`) add to this.
- **review**: no automatic check exists, or the available check is not enabled. The reviewer looks for the pattern in every change that touches `kestrel_core/`.
- **sanitizers**: the `asan-ubsan` and `tsan` presets and the `gcc-debug` CI build catch some undefined behaviour at run time. They are a safety net, not a proof.

A `NOLINT` on a check listed here, or a reviewed pattern that is knowingly kept, needs an entry in [misra-deviations.md](misra-deviations.md) in the same change.

## Rules

| Rule | Topic | Enforcement | Notes |
|---|---|---|---|
| 0.0.1 | No unreachable code in a function | review | `clang-diagnostic-unreachable-code` only fires when that warning is turned on, which it is not. |
| 0.1.2 | A returned value is used | `modernize-use-nodiscard` | Pair with `[[nodiscard]]` on functions returning `std::expected` or status values. |
| 0.2.x | No unused parameters or declarations | `misc-unused-parameters`, `misc-unused-using-decls` | `-Wextra` also flags unused parameters. |
| 4.1.3 | No undefined or critical unspecified behaviour | `clang-analyzer-*` | Plus the `asan-ubsan` preset and the `gcc-debug` build, which run with sanitizers. |
| 5.10.1 | No reserved or ill-formed identifiers | `bugprone-reserved-identifier` | Naming style itself is `readability-identifier-naming`. |
| 8.2.2 | No C-style casts | `cppcoreguidelines-pro-type-cstyle-cast` | |
| 8.2.3 | A cast does not remove `const` or `volatile` | `cppcoreguidelines-pro-type-const-cast` | |
| 8.2.5 | No `reinterpret_cast` | review | `cppcoreguidelines-pro-type-reinterpret-cast` exists but is disabled project-wide in `.clang-tidy`, and is not enabled for `kestrel_core` alone yet. There is currently no use in `kestrel_core`. |
| 8.2.10 | No direct or indirect recursion | review | `misc-no-recursion` exists but is disabled in `.clang-tidy`. |
| 9.3.1 | Bodies of `if`, loops and `switch` are compound statements | `readability-braces-around-statements` | |
| 9.4.1 | `if / else if` chains end with `else` | review | No clang-tidy check. |
| 9.4.2 | `switch` is well formed: every case ends, a `default` exists | review | Compiler `-Wimplicit-fallthrough` (part of `-Wextra` on GCC) covers fall-through only. |
| 9.6.1 | No `goto` | `cppcoreguidelines-avoid-goto` | |
| 10.0.1 | One variable per declaration | `readability-isolate-declaration` | |
| 10.1.1 | Pointer and reference parameters are `const` where possible | `readability-non-const-parameter`, `misc-const-correctness` | |
| 10.2.1 | Enumerations have an explicit underlying type | review | No clang-tidy check for this. `performance-enum-size` is about size only. |
| 11.6.1 | Variables are initialised | `cppcoreguidelines-init-variables`, `cppcoreguidelines-pro-type-member-init` | |
| 12.x | Unions are not used to reinterpret data | `cppcoreguidelines-pro-type-union-access` | Use `std::bit_cast` or shifts instead. |
| 13.3.1 | Virtual functions use `override` / `final` correctly | `modernize-use-override` | |
| 15.0.1 | Special member functions follow the rule of zero or five | `cppcoreguidelines-special-member-functions` | |
| 18.4.1 | Functions that cannot tolerate exceptions are `noexcept` and do not throw | `bugprone-exception-escape` | The project also requires `noexcept` on hot paths (`AGENTS.md` section 4, rule 5). |
| 19.0.2 | No function-like macros | `cppcoreguidelines-macro-usage` | Catch2 test macros are external and are not project macros. |
| 21.2.2 | No unsafe C string and memory functions | `bugprone-unsafe-functions` | |
| 21.10.1 | No C variadic argument handling | `cppcoreguidelines-pro-type-vararg` | |
| 28.6.3 | A moved-from object is not used | `bugprone-use-after-move` | |
| 7.0.x | No lossy implicit arithmetic conversions | `bugprone-narrowing-conversions` | Also covers the `cppcoreguidelines-narrowing-conversions` alias. Compiler `-Wconversion` is not enabled. |

## Changing the subset

1. Add or remove the row in this file and say how it is enforced.
2. If a clang-tidy check is added, name it in `.clang-tidy`, run `clang-tidy-18` over `kestrel_core` and `kestrel_eval`, and fix or record every finding.
3. Do not remove a check from `.clang-tidy` to make a change pass. Record a deviation instead.
