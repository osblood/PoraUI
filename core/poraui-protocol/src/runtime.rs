//! Runtime discovery and protocol handshake verification for Mode B `poraui_bridge` cdylibs.
//!
//! Pure safe Rust (`#![forbid(unsafe_code)]`) with zero extra dependencies and full
//! `wasm32-unknown-unknown` compilation compatibility.

use std::path::{Path, PathBuf};

use blood_bridge::{BinReader, BinWriter, BridgeError, BridgeSession};

use crate::widgets::WIDGET_CATALOG;

/// Pora.UI package version compiled into this `poraui-protocol` crate.
pub const PORAUI_VERSION: &str = env!("CARGO_PKG_VERSION");
/// RPC operation querying Pora.UI widget protocol version metadata (`PUI1`).
pub const OP_PROTOCOL_INFO: u32 = 0x4257_0002;
/// Wire magic `"PUI1"` (`0x5055_4931`) returned by [`OP_PROTOCOL_INFO`].
pub const PROTOCOL_INFO_MAGIC: u32 = 0x5055_4931;
/// Expected binary widget schema version (`core/poraui-protocol/schema/poraui_widgets_schema.json`).
pub const EXPECTED_SCHEMA_VERSION: u16 = 1;
/// Primary environment variable overriding Mode B `poraui_bridge` cdylib resolution.
pub const BRIDGE_LIB_ENV: &str = "PORAUI_BRIDGE_LIB";
/// Legacy environment variable retained for backwards compatibility with existing examples/tests.
pub const LEGACY_BRIDGE_LIB_ENV: &str = "BLOOD_BRIDGE_PORAUI_LIB";
/// Base GitHub Releases download URL used for prebuilt `poraui_bridge` cdylibs.
pub const RELEASE_BASE_URL: &str = "https://github.com/Porabuild/PoraUI/releases/download";

/// Decoded `OP_PROTOCOL_INFO` handshake metadata returned by a `poraui_bridge` cdylib.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BridgeProtocolInfo {
    /// Binary widget schema version compiled into the cdylib.
    pub schema_version: u16,
    /// Number of widgets registered in the cdylib's `BWT1` dispatcher.
    pub widget_count: u16,
    /// Pora.UI release version string compiled into the cdylib (without leading `v`).
    pub poraui_version: String,
}

impl BridgeProtocolInfo {
    /// Encode this handshake record in the little-endian `PUI1` wire format.
    #[must_use]
    pub fn encode(&self) -> Vec<u8> {
        let mut w = BinWriter::with_capacity(24);
        w.write_u32(PROTOCOL_INFO_MAGIC);
        w.write_u16(self.schema_version);
        w.write_u16(self.widget_count);
        w.write_str(&self.poraui_version);
        w.into_bytes()
    }

    /// Decode a `PUI1` handshake reply, rejecting bad magic, truncation, or trailing bytes.
    #[must_use]
    pub fn decode(bytes: &[u8]) -> Option<Self> {
        let mut r = BinReader::new(bytes);
        if r.read_u32()? != PROTOCOL_INFO_MAGIC {
            return None;
        }
        let schema_version = r.read_u16()?;
        let widget_count = r.read_u16()?;
        let poraui_version = r.read_str()?.to_owned();
        if !r.is_eof() {
            return None;
        }
        Some(Self {
            schema_version,
            widget_count,
            poraui_version,
        })
    }
}

/// Query [`BridgeProtocolInfo`] from an open Mode B `poraui_bridge` session.
pub fn query_protocol_info(session: &mut BridgeSession) -> Result<BridgeProtocolInfo, BridgeError> {
    let reply = session.rpc(OP_PROTOCOL_INFO, &[])?;
    BridgeProtocolInfo::decode(&reply).ok_or(BridgeError::MalformedReply {
        op: OP_PROTOCOL_INFO,
    })
}

/// Verify that an open Mode B `poraui_bridge` cdylib matches this crate's schema version,
/// widget catalog size, and Pora.UI version.
pub fn verify_bridge_protocol(
    session: &mut BridgeSession,
) -> Result<BridgeProtocolInfo, BridgeError> {
    session.expect_schema(crate::widgets::SCHEMA_FINGERPRINT)?;
    let info = query_protocol_info(session).map_err(|err| BridgeError::LoadFailed {
        path: PathBuf::from("poraui_bridge"),
        reason: format!(
            "bridge runtime did not answer OP_PROTOCOL_INFO handshake ({err}); \
             it may be from an older Pora.UI release. Fetch matching v{PORAUI_VERSION} with: \
             python3 scripts/fetch_runtime.py --version {PORAUI_VERSION}"
        ),
    })?;
    verify_protocol_info(
        &info,
        EXPECTED_SCHEMA_VERSION,
        WIDGET_CATALOG.len(),
        PORAUI_VERSION,
    )?;
    Ok(info)
}

fn verify_protocol_info(
    info: &BridgeProtocolInfo,
    expected_schema: u16,
    expected_widgets: usize,
    expected_version: &str,
) -> Result<(), BridgeError> {
    if info.schema_version != expected_schema {
        return Err(BridgeError::LoadFailed {
            path: PathBuf::from("poraui_bridge"),
            reason: format!(
                "protocol schema mismatch: expected v{expected_schema}, found v{}. \
                 Fetch matching v{expected_version} with: \
                 python3 scripts/fetch_runtime.py --version {expected_version}",
                info.schema_version
            ),
        });
    }
    if usize::from(info.widget_count) != expected_widgets {
        return Err(BridgeError::LoadFailed {
            path: PathBuf::from("poraui_bridge"),
            reason: format!(
                "widget catalog count mismatch: expected {expected_widgets}, found {}. \
                 Fetch matching v{expected_version} with: \
                 python3 scripts/fetch_runtime.py --version {expected_version}",
                info.widget_count
            ),
        });
    }
    if info.poraui_version != expected_version {
        return Err(BridgeError::LoadFailed {
            path: PathBuf::from("poraui_bridge"),
            reason: format!(
                "Pora.UI bridge version mismatch: expected {expected_version}, found {}. \
                 Fetch matching v{expected_version} with: \
                 python3 scripts/fetch_runtime.py --version {expected_version}",
                info.poraui_version
            ),
        });
    }
    Ok(())
}

/// Return the prebuilt release target triple for the current host OS and CPU architecture.
#[must_use]
pub fn host_target_triple() -> Option<&'static str> {
    if cfg!(all(target_os = "macos", target_arch = "aarch64")) {
        Some("aarch64-apple-darwin")
    } else if cfg!(all(target_os = "windows", target_arch = "x86_64")) {
        Some("x86_64-pc-windows-msvc")
    } else if cfg!(all(target_os = "linux", target_arch = "x86_64")) {
        Some("x86_64-unknown-linux-gnu")
    } else if cfg!(all(target_os = "linux", target_arch = "aarch64")) {
        Some("aarch64-unknown-linux-gnu")
    } else {
        None
    }
}

/// Return the canonical shared-library filename for the current platform.
#[must_use]
pub const fn expected_lib_filename() -> &'static str {
    if cfg!(target_os = "windows") {
        "poraui_bridge.dll"
    } else if cfg!(target_os = "macos") {
        "libporaui_bridge.dylib"
    } else {
        "libporaui_bridge.so"
    }
}

/// Return the GitHub Release asset filename for `version` on the current host platform.
#[must_use]
pub fn expected_release_asset(version: &str) -> Option<String> {
    let ver = version.strip_prefix('v').unwrap_or(version);
    let triple = host_target_triple()?;
    let ext = if cfg!(target_os = "windows") {
        "dll"
    } else if cfg!(target_os = "macos") {
        "dylib"
    } else {
        "so"
    };
    Some(format!("poraui-bridge-{ver}-{triple}.{ext}"))
}

/// Return the GitHub Release download URL for `version`'s prebuilt `poraui_bridge` cdylib.
#[must_use]
pub fn release_download_url(version: &str) -> Option<String> {
    let ver = version.strip_prefix('v').unwrap_or(version);
    let asset = expected_release_asset(ver)?;
    Some(format!("{RELEASE_BASE_URL}/v{ver}/{asset}"))
}

/// Return the version-pinned local cache directory for `version`.
///
/// Mirrors `scripts/fetch_runtime.py::default_cache_dir` exactly.
#[must_use]
pub fn default_cache_dir(version: &str) -> Option<PathBuf> {
    default_cache_dir_with(version, |key| std::env::var_os(key).map(PathBuf::from))
}

fn default_cache_dir_with<F>(version: &str, mut get_var: F) -> Option<PathBuf>
where
    F: FnMut(&str) -> Option<PathBuf>,
{
    let ver = version.strip_prefix('v').unwrap_or(version);
    if cfg!(target_os = "windows") {
        let base = get_var("LOCALAPPDATA")
            .filter(|p| !p.as_os_str().is_empty())
            .or_else(|| get_var("USERPROFILE").filter(|p| !p.as_os_str().is_empty()))?;
        return Some(base.join("poraui").join(format!("v{ver}")));
    }
    if let Some(xdg) = get_var("XDG_CACHE_HOME").filter(|p| !p.as_os_str().is_empty()) {
        return Some(xdg.join("poraui").join(format!("v{ver}")));
    }
    let home = get_var("HOME").filter(|p| !p.as_os_str().is_empty())?;
    if cfg!(target_os = "macos") {
        Some(
            home.join("Library")
                .join("Caches")
                .join("poraui")
                .join(format!("v{ver}")),
        )
    } else {
        Some(home.join(".cache").join("poraui").join(format!("v{ver}")))
    }
}

/// Return the ordered non-env candidate paths searched by [`resolve_bridge_lib`].
#[must_use]
pub fn candidate_bridge_paths() -> Vec<PathBuf> {
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(Path::to_path_buf));
    let cache_dir = default_cache_dir(PORAUI_VERSION);
    candidate_bridge_paths_with(exe_dir.as_deref(), cache_dir.as_deref(), PORAUI_VERSION)
}

fn candidate_bridge_paths_with(
    exe_dir: Option<&Path>,
    cache_dir: Option<&Path>,
    version: &str,
) -> Vec<PathBuf> {
    let canonical = expected_lib_filename();
    let asset = expected_release_asset(version);
    let mut paths = Vec::new();
    if let Some(dir) = exe_dir {
        paths.push(dir.join(canonical));
        if let Some(ref name) = asset {
            paths.push(dir.join(name));
        }
    }
    if let Some(dir) = cache_dir {
        paths.push(dir.join(canonical));
        if let Some(ref name) = asset {
            paths.push(dir.join(name));
        }
    }
    paths
}

/// Locate the Mode B `poraui_bridge` cdylib in deterministic order:
///
/// 1. `PORAUI_BRIDGE_LIB` environment variable (if set and non-empty; fails immediately if missing).
/// 2. `BLOOD_BRIDGE_PORAUI_LIB` environment variable (legacy alias; same rule).
/// 3. Co-located next to the current executable (`<exe_dir>/<lib_name>` or release asset name).
/// 4. Version-pinned local cache (`default_cache_dir(PORAUI_VERSION)`).
pub fn resolve_bridge_lib() -> Result<PathBuf, BridgeError> {
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(Path::to_path_buf));
    let cache_dir = default_cache_dir(PORAUI_VERSION);
    resolve_bridge_lib_with(
        |key| std::env::var(key).ok(),
        exe_dir.as_deref(),
        cache_dir.as_deref(),
        PORAUI_VERSION,
    )
}

fn resolve_bridge_lib_with<F>(
    mut get_env: F,
    exe_dir: Option<&Path>,
    cache_dir: Option<&Path>,
    version: &str,
) -> Result<PathBuf, BridgeError>
where
    F: FnMut(&str) -> Option<String>,
{
    for var in [BRIDGE_LIB_ENV, LEGACY_BRIDGE_LIB_ENV] {
        if let Some(raw) = get_env(var) {
            let trimmed = raw.trim();
            if !trimmed.is_empty() {
                let path = PathBuf::from(trimmed);
                if path.is_file() {
                    return Ok(path);
                }
                return Err(BridgeError::LoadFailed {
                    path,
                    reason: format!("{var} is set, but the file does not exist"),
                });
            }
        }
    }

    let candidates = candidate_bridge_paths_with(exe_dir, cache_dir, version);
    for candidate in &candidates {
        if candidate.is_file() {
            return Ok(candidate.clone());
        }
    }

    let searched = if candidates.is_empty() {
        "(none)".to_owned()
    } else {
        candidates
            .iter()
            .map(|p| p.display().to_string())
            .collect::<Vec<_>>()
            .join(", ")
    };
    let dl_hint = release_download_url(version)
        .map(|url| format!(" or download {url}"))
        .unwrap_or_default();
    Err(BridgeError::LoadFailed {
        path: PathBuf::from(expected_lib_filename()),
        reason: format!(
            "could not find Pora.UI v{version} bridge runtime. Searched: [{searched}]. \
             Install it with: python3 scripts/fetch_runtime.py --version {version}{dl_hint}"
        ),
    })
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use blood_bridge::{BridgeEvent, BridgeTransport, HEADER_WORDS, MockTransport, RenderTier};

    use super::*;

    struct InfoTransport {
        inner: Arc<MockTransport>,
        reply: Vec<u8>,
        fingerprint: Option<u64>,
    }

    impl BridgeTransport for InfoTransport {
        fn create(&self, w: f32, h: f32, s: f32, f: u32, init: &[u8]) -> Result<u64, BridgeError> {
            self.inner.create(w, h, s, f, init)
        }
        fn destroy(&self, h: u64) -> bool {
            self.inner.destroy(h)
        }
        fn configure(&self, h: u64, d: bool, s: f32, t: u32, c: &[u8]) -> Result<(), BridgeError> {
            self.inner.configure(h, d, s, t, c)
        }
        fn resize(&self, h: u64, w: f32, ht: f32) -> Result<(), BridgeError> {
            self.inner.resize(h, w, ht)
        }
        fn step(
            &self,
            h: u64,
            now: u64,
            k: u32,
            m: u32,
            a: i32,
            b: i32,
            hdr: &mut [u32; HEADER_WORDS],
        ) -> Result<(), BridgeError> {
            self.inner.step(h, now, k, m, a, b, hdr)
        }
        fn edit(
            &self,
            h: u64,
            id: u64,
            now: u64,
            basis: u64,
            cmd: u32,
            anc: u32,
            car: u32,
            data: &[u8],
            hdr: &mut [u32; HEADER_WORDS],
        ) -> Result<bool, BridgeError> {
            self.inner.edit(h, id, now, basis, cmd, anc, car, data, hdr)
        }
        fn set_preedit(&self, h: u64, u: &[u8], s: u32, e: u32) -> Result<bool, BridgeError> {
            self.inner.set_preedit(h, u, s, e)
        }
        fn clear_preedit(&self, h: u64) -> Result<bool, BridgeError> {
            self.inner.clear_preedit(h)
        }
        fn set_clipboard(&self, h: u64, t: &[u8]) -> Result<bool, BridgeError> {
            self.inner.set_clipboard(h, t)
        }
        fn take_clipboard(&self, h: u64, o: &mut [u8]) -> Result<usize, BridgeError> {
            self.inner.take_clipboard(h, o)
        }
        fn dispatch_rpc(
            &self,
            h: u64,
            now_ns: u64,
            op: u32,
            req: &[u8],
            reply_out: &mut [u8],
            hdr: &mut [u32; HEADER_WORDS],
        ) -> Result<usize, BridgeError> {
            if op == OP_PROTOCOL_INFO {
                let _ = self.inner.step(h, now_ns.max(1), 0, 0, 0, 0, hdr);
                if reply_out.len() >= self.reply.len() {
                    reply_out[..self.reply.len()].copy_from_slice(&self.reply);
                }
                return Ok(self.reply.len());
            }
            self.inner.dispatch_rpc(h, now_ns, op, req, reply_out, hdr)
        }
        fn read_quads(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_quads(h, f, u)
        }
        fn read_tris(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_tris(h, f, u)
        }
        fn read_strokes(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_strokes(h, f, u)
        }
        fn read_clips(&self, h: u64, f: &mut [f32]) -> usize {
            self.inner.read_clips(h, f)
        }
        fn read_runs(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_runs(h, f, u)
        }
        fn read_text(&self, h: u64, o: &mut [u8]) -> usize {
            self.inner.read_text(h, o)
        }
        fn read_names(&self, h: u64, o: &mut [u8]) -> usize {
            self.inner.read_names(h, o)
        }
        fn read_a11y(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_a11y(h, f, u)
        }
        fn read_slots(&self, h: u64, f: &mut [f32], u: &mut [u32]) -> usize {
            self.inner.read_slots(h, f, u)
        }
        fn drain_events(&self, h: u64, u: &mut [u32], p: &mut [u8]) -> usize {
            let _: Option<BridgeEvent> = None;
            self.inner.drain_events(h, u, p)
        }
        fn copy_pixels(&self, h: u64, fmt: u32, o: &mut [u8]) -> usize {
            self.inner.copy_pixels(h, fmt, o)
        }
        fn schema_fingerprint(&self) -> Option<u64> {
            self.fingerprint
        }
    }

    #[test]
    fn protocol_info_codec_round_trip_and_rejects_bad_input() {
        let info = BridgeProtocolInfo {
            schema_version: EXPECTED_SCHEMA_VERSION,
            widget_count: WIDGET_CATALOG.len() as u16,
            poraui_version: PORAUI_VERSION.to_owned(),
        };
        let encoded = info.encode();
        assert_eq!(BridgeProtocolInfo::decode(&encoded), Some(info));
        for cut in 0..encoded.len() {
            assert!(BridgeProtocolInfo::decode(&encoded[..cut]).is_none());
        }
        let mut with_trailing = encoded.clone();
        with_trailing.push(0);
        assert!(BridgeProtocolInfo::decode(&with_trailing).is_none());
        let mut bad_magic = encoded;
        bad_magic[0] ^= 0xFF;
        assert!(BridgeProtocolInfo::decode(&bad_magic).is_none());
    }

    #[test]
    fn verify_bridge_protocol_accepts_matching_and_rejects_mismatches() {
        let ok_info = BridgeProtocolInfo {
            schema_version: EXPECTED_SCHEMA_VERSION,
            widget_count: WIDGET_CATALOG.len() as u16,
            poraui_version: PORAUI_VERSION.to_owned(),
        };
        let transport: Arc<dyn BridgeTransport> = Arc::new(InfoTransport {
            inner: MockTransport::new(),
            reply: ok_info.encode(),
            fingerprint: Some(crate::widgets::SCHEMA_FINGERPRINT),
        });
        let mut session =
            BridgeSession::open(transport, 320.0, 200.0, 1.0, RenderTier::VectorPod, &[])
                .expect("open mock session");
        assert_eq!(verify_bridge_protocol(&mut session), Ok(ok_info.clone()));

        let bad_fp_transport: Arc<dyn BridgeTransport> = Arc::new(InfoTransport {
            inner: MockTransport::new(),
            reply: ok_info.encode(),
            fingerprint: Some(crate::widgets::SCHEMA_FINGERPRINT ^ 1),
        });
        let mut bad_fp_session = BridgeSession::open(
            bad_fp_transport,
            320.0,
            200.0,
            1.0,
            RenderTier::VectorPod,
            &[],
        )
        .expect("open fingerprint mismatch session");
        assert!(matches!(
            verify_bridge_protocol(&mut bad_fp_session),
            Err(BridgeError::SchemaMismatch { .. })
        ));

        let bad_ver = BridgeProtocolInfo {
            poraui_version: "0.2.0".to_owned(),
            ..ok_info.clone()
        };
        let bad_transport: Arc<dyn BridgeTransport> = Arc::new(InfoTransport {
            inner: MockTransport::new(),
            reply: bad_ver.encode(),
            fingerprint: None,
        });
        let mut bad_session =
            BridgeSession::open(bad_transport, 320.0, 200.0, 1.0, RenderTier::VectorPod, &[])
                .expect("open mismatch session");
        let err = verify_bridge_protocol(&mut bad_session).unwrap_err();
        assert!(err.to_string().contains("version mismatch"), "{err}");

        assert!(
            verify_protocol_info(
                &BridgeProtocolInfo {
                    schema_version: 2,
                    ..ok_info.clone()
                },
                EXPECTED_SCHEMA_VERSION,
                WIDGET_CATALOG.len(),
                PORAUI_VERSION
            )
            .unwrap_err()
            .to_string()
            .contains("schema mismatch")
        );
        assert!(
            verify_protocol_info(
                &BridgeProtocolInfo {
                    widget_count: 10,
                    ..ok_info
                },
                EXPECTED_SCHEMA_VERSION,
                WIDGET_CATALOG.len(),
                PORAUI_VERSION
            )
            .unwrap_err()
            .to_string()
            .contains("widget catalog count mismatch")
        );
    }

    #[test]
    fn resolve_bridge_lib_respects_precedence_and_errors_cleanly() {
        let base =
            std::env::temp_dir().join(format!("poraui-runtime-resolve-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        let exe_dir = base.join("exe");
        let cache_dir = base.join("cache");
        let env_file = base.join("override.bin");
        let legacy_file = base.join("legacy.bin");
        std::fs::create_dir_all(&exe_dir).unwrap();
        std::fs::create_dir_all(&cache_dir).unwrap();
        std::fs::write(&env_file, b"env").unwrap();
        std::fs::write(&legacy_file, b"legacy").unwrap();
        let exe_lib = exe_dir.join(expected_lib_filename());
        let cache_lib = cache_dir.join(expected_lib_filename());
        std::fs::write(&exe_lib, b"exe").unwrap();
        std::fs::write(&cache_lib, b"cache").unwrap();

        // 1. Primary env wins over everything.
        let p = resolve_bridge_lib_with(
            |k| match k {
                BRIDGE_LIB_ENV => Some(env_file.to_string_lossy().into_owned()),
                LEGACY_BRIDGE_LIB_ENV => Some(legacy_file.to_string_lossy().into_owned()),
                _ => None,
            },
            Some(&exe_dir),
            Some(&cache_dir),
            "0.3.0",
        )
        .unwrap();
        assert_eq!(p, env_file);

        // 2. Missing explicit env fails immediately (no silent fallback).
        let err = resolve_bridge_lib_with(
            |k| {
                (k == BRIDGE_LIB_ENV)
                    .then(|| base.join("missing.bin").to_string_lossy().into_owned())
            },
            Some(&exe_dir),
            Some(&cache_dir),
            "0.3.0",
        )
        .unwrap_err();
        assert!(err.to_string().contains(BRIDGE_LIB_ENV), "{err}");

        // 3. Legacy env wins over exe/cache.
        let p = resolve_bridge_lib_with(
            |k| (k == LEGACY_BRIDGE_LIB_ENV).then(|| legacy_file.to_string_lossy().into_owned()),
            Some(&exe_dir),
            Some(&cache_dir),
            "0.3.0",
        )
        .unwrap();
        assert_eq!(p, legacy_file);

        // 4. Co-located next to exe wins over cache.
        let p =
            resolve_bridge_lib_with(|_| None, Some(&exe_dir), Some(&cache_dir), "0.3.0").unwrap();
        assert_eq!(p, exe_lib);

        // 5. Cache wins when exe_dir has no lib.
        std::fs::remove_file(&exe_lib).unwrap();
        let p =
            resolve_bridge_lib_with(|_| None, Some(&exe_dir), Some(&cache_dir), "0.3.0").unwrap();
        assert_eq!(p, cache_lib);

        // 6. Missing everywhere returns actionable fetch hint.
        std::fs::remove_file(&cache_lib).unwrap();
        let err = resolve_bridge_lib_with(|_| None, Some(&exe_dir), Some(&cache_dir), "0.3.0")
            .unwrap_err();
        assert!(
            err.to_string().contains("fetch_runtime.py --version 0.3.0"),
            "{err}"
        );

        let _ = std::fs::remove_dir_all(&base);
    }
}
