#!/usr/bin/env python3
"""Measure the 18 release cases serially. Interleave direct and revision-cached frames."""

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
PICKERS = ("listbox", "table", "select", "autocomplete", "combobox", "commandpalette")
SIZES = (50, 200, 1000)


def run(cmd):
    p = subprocess.run(
        cmd, cwd=ROOT, check=False, capture_output=True, encoding="utf-8"
    )
    if p.returncode:
        raise RuntimeError(
            f"{cmd} exited {p.returncode}\n{p.stderr[-1800:]}\n{p.stdout[-800:]}"
        )
    return json.loads(p.stdout)


def collect(binary, runs):
    data = []
    for n in SIZES:
        for i in range(runs):
            kinds = PICKERS[i % len(PICKERS) :] + PICKERS[: i % len(PICKERS)]
            for name in kinds:
                for mode in ("memo", "direct") if i % 2 == 0 else ("direct", "memo"):
                    r = run([str(binary), "--measure", name, str(n), mode])
                    assert (
                        r["name"] == name
                        and r["rows"] == n
                        and r["memo"] == (mode == "memo")
                    )
                    if r["allocations"] or r["allocated_bytes"]:
                        raise AssertionError(f"Warm heap regression: {r}")
                    data.append(r)
        print(f"{n} rows · {runs} runs · both emission modes", flush=True)
    return data


def summarize(samples, runs):
    results = []
    for name in PICKERS:
        for rows in SIZES:
            record = {"name": name, "rows": rows}
            for memo in [False, True]:
                data = [
                    s
                    for s in samples
                    if s["name"] == name and s["rows"] == rows and s["memo"] == memo
                ]
                if len(data) != runs:
                    raise ValueError(
                        f"Expected {runs} reports for {name} {rows} memo={memo}, got {len(data)}"
                    )
                timings = [s["elapsed_ns"] / s["iterations"] / 1000 for s in data]
                key = "memo" if memo else "direct"
                record[key] = {
                    "runs": runs,
                    "min_us": round(min(timings), 3),
                    "median_us": round(median(timings), 3),
                    "max_us": round(max(timings), 3),
                    "peak_rss_bytes": max(s["peak_rss_bytes"] for s in data),
                    "allocations": max(s["allocations"] for s in data),
                    "allocated_bytes": max(s["allocated_bytes"] for s in data),
                }
                if len({s["digest"] for s in data}) != 1 or any(
                    s["digest"] != s["iterations"] * s["nodes"] for s in data
                ):
                    raise AssertionError("Frame checksum changed")
                if memo and (
                    record["nodes"] != data[0]["nodes"]
                    or record["semantics"] != data[0]["semantics"]
                ):
                    raise AssertionError(
                        f"Changed node or accessibility count in {name}"
                    )
                record.update(nodes=data[0]["nodes"], semantics=data[0]["semantics"])
            results.append(record)
    return results


def write(path, result):
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


def measure_windows(counter, record, runs):
    # Blood 0.0.28 only supports live-heap output on POSIX. The independent
    # diagnostic executable tracks host allocation calls in the emitted IR.
    # This includes the process-lifetime std.rt argv storage on Windows.
    args = [str(counter.resolve()), "--profile", record["name"], str(record["rows"])]
    expected = 16 + 16 * len(args) + sum(len(arg.encode("utf-8")) for arg in args) + 8
    results = []
    for _ in range(runs):
        process = subprocess.run(
            args, cwd=ROOT, capture_output=True, encoding="utf-8", check=True
        )
        if int(process.stdout.strip()) != 200 * record["nodes"]:
            raise RuntimeError("Diagnostic frame checksum drift")
        sample = json.loads(process.stderr)
        if (
            sample["incomplete"]
            or sample["live_count"] != 1
            or sample["live_bytes"] != expected
        ):
            raise RuntimeError(
                f"Heap still live outside the Windows argument cache: {sample}, cache={expected}"
            )
        if sample["heap_allocs"] < 1 or sample["peak_bytes"] <= expected:
            raise RuntimeError("No heap data received")
        results.append(sample)
    stats = {key: max(sample[key] for sample in results) for key in results[0]}
    stats.update(
        dropped=0,
        source="Blood IR host allocations",
        argument_cache_bytes=expected,
        rss_bytes=record["memo"]["peak_rss_bytes"],
    )
    return stats, results


def windows_hardware(gpu_name):
    hardware = run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            r"""
        $ErrorActionPreference = 'Stop'
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        $cpu = Get-CimInstance Win32_Processor
        if ($cpu.Architecture -ne 9) { throw 'Physical measurements require an x64 CPU' }
        $os = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
        [ordered]@{
            cpu = $cpu.Name.Trim()
            adapters = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion)
            ram_bytes = (Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum).Sum
            windows = "$($os.DisplayVersion) build $($os.CurrentBuild).$($os.UBR)"
        } | ConvertTo-Json -Depth 3
        """,
        ]
    )
    adapters = hardware.pop("adapters")
    if gpu_name is not None:
        adapters = [gpu for gpu in adapters if gpu["Name"] == gpu_name]
    if len(adapters) != 1:
        raise ValueError(
            "Use --windows-gpu with the unique name of the verified D3D12 adapter"
        )
    return dict(hardware, gpu=adapters[0]["Name"], driver=adapters[0]["DriverVersion"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=11)
    parser.add_argument(
        "--compare-only",
        action="store_true",
        help="Only run the interleaved comparison",
    )
    parser.add_argument("--from-samples", type=Path)
    parser.add_argument(
        "--windows-gpu",
        help="Exact name of the verified replay GPU on multi-adapter PCs",
    )
    parser.add_argument(
        "--windows-counter",
        type=Path,
        help="Diagnostic executable from scripts/windows/native.py",
    )
    args = parser.parse_args()
    if args.runs < 11:
        parser.error("Use at least 11 independent runs")
    host = {
        "os": platform.system(),
        "architecture": platform.machine(),
        "python": sys.version.split()[0],
    }
    if host["os"] == "Windows" and not args.compare_only:
        host.update(windows_hardware(args.windows_gpu))
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    samples = (
        json.loads(args.from_samples.read_text(encoding="utf-8-sig"))
        if args.from_samples
        else collect(args.bin.resolve(), args.runs)
    )
    write(out / "samples.json", samples)
    results = summarize(samples, args.runs)
    write(out / "pickers.json", results)
    if args.compare_only:
        return
    bench = run(
        [
            "blood",
            "--json",
            "bench",
            "benchmarks/rows.blood",
            "--samples",
            str(args.runs),
        ]
    )
    write(out / "blood-bench.json", bench)
    if not bench["ok"] or len(bench["benchmarks"]) != 18:
        raise RuntimeError("Missing benchmark")
    for record in results:
        name, n = record["name"], record["rows"]
        case = f"benchmarks.bench_{name}_{n}"
        stat = next(b["stats"] for b in bench["benchmarks"] if b["name"] == case)
        if stat["allocs_per_iter"] != 0 or stat["heap_bytes_per_iter"] != 0:
            raise RuntimeError(f"Warm allocation in {case}")
        record["bench_stats"] = stat
        profile = run(
            [
                "blood",
                "--json",
                "profile",
                "benchmarks.main",
                "--release",
                "--alloc",
                "--heap-live",
                "--runs",
                str(args.runs),
                "--",
                "--profile",
                name,
                str(n),
            ]
        )
        if not profile["ok"] or profile["summary"]["runs"] != args.runs:
            raise RuntimeError(f"Incomplete profiling in {case}")
        write(out / f"{name}-{n}-profile.json", profile)
        record["profile"] = {
            key: profile["summary"][key]
            for key in [
                "runs",
                "heap_allocs",
                "heap_bytes",
                "rss_bytes",
                "binary_bytes",
                "wall_ns",
            ]
        }
        if profile["heap_live"] is None:
            if (
                platform.system() != "Windows"
                or not args.windows_counter
                or "POSIX-only" not in (profile["note"] or "")
            ):
                raise RuntimeError(
                    "Live-heap profiling unavailable. On Windows supply --windows-counter."
                )
            measured, series = measure_windows(args.windows_counter, record, args.runs)
            record["profile"].update(measured)
            write(out / f"{name}-{n}-host-heap.json", series)
        else:
            for key in [
                "peak_bytes",
                "live_count",
                "live_bytes",
                "dropped",
                "incomplete",
            ]:
                record["profile"][key] = profile["heap_live"][key]
            if (
                record["profile"]["live_bytes"]
                or record["profile"]["dropped"]
                or record["profile"]["incomplete"]
            ):
                raise RuntimeError(
                    f"Incomplete heap accounting or live allocations in {case}"
                )
        if record["profile"]["rss_bytes"] is None:
            raise RuntimeError(f"Missing peak resident set for {case}")
        print(
            f"{name} {n}: {stat['median_ns_per_iter'] / 1000:.2f} µs, {record['profile']['peak_bytes']} B peak heap",
            flush=True,
        )
    write(out / "pickers.json", results)
    write(out / "platform.json", host)


if __name__ == "__main__":
    main()
