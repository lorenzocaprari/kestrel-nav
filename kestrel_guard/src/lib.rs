#![forbid(unsafe_code)]

/// Returns the V0 placeholder crate version string.
pub fn version() -> &'static str {
    "0.0.0"
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_is_v0_placeholder() {
        assert_eq!(version(), "0.0.0");
    }
}
