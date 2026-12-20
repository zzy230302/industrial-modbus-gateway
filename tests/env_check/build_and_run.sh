#!/bin/sh
# macOS / Linux 备用：用系统自带的 cc（clang 或 gcc）编译运行。
set -e
cd "$(dirname "$0")"
mkdir -p build
cc -std=c99 -Wall -Wextra -Werror -pedantic -o build/env_check env_check.c
./build/env_check
