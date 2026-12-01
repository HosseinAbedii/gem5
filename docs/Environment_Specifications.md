# Environment Specifications

Verified in the WSL Ubuntu project on 2026-11-28. The captured command output is in [environment_check.log](../logs/environment_check.log). Run `bash scripts/check_environment.sh` from the project root to repeat the check.

## Platform

| Item | Observed value |
| --- | --- |
| Distribution | Ubuntu 24.04.4 LTS (Noble Numbat) |
| Environment | WSL2 |
| Kernel | Linux 6.6.87.2-microsoft-standard-WSL2 |
| Architecture | aarch64 (Ubuntu packages report arm64) |
| Logical CPUs | 8 |
| Memory at check time | 7.5 GiB total; 11 GiB swap |

## Build tools and dependencies

| Component | Observed value |
| --- | --- |
| C++ compiler | GNU g++ 13.3.0 |
| Compiler package | build-essential 12.10ubuntu1, installed for arm64 |
| Python | 3.12.3 |
| Python development headers | python3-dev 3.12.3-0ubuntu2.1; `Python.h` is available under `/usr/include/python3.12` |
| SCons | 4.11.1, installed in the project `.venv` |
| GNU m4 | 1.4.19, available at `.local/root/usr/bin/m4` |
| zlib development files | zlib1g-dev 1:1.3.dfsg-3.1ubuntu2.3, installed for arm64 |
| GNU Make | 4.3 |
| Git | 2.43.0 |

The environment check prepends the project-local `.local/root/usr/bin` and `.venv/bin` directories to `PATH`, matching the local m4 and SCons locations.

## Optional support and build state

The `protoc` executable was not found when checked. gem5's build log reports that Protocol Buffers tracing support is unavailable without it; it is optional for the core build.

The RISCV optimized executable `gem5/build/RISCV/gem5.opt` was not present during the check. This describes the observed build state, not a required environment dependency.
