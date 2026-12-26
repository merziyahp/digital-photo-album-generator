#!/usr/bin/env bash
# Build the same video tools shipped with the Photo Story downloads.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
output="${1:-build/media-tools}"
mkdir -p "$output/sources" "$output/bin" "$output/notices"
output="$(cd "$output" && pwd)"

ffmpeg_version=9.1
x264_commit=b35605ace3ddf7c1a5d67a2eb553f034aef41d55
ffmpeg_archive="ffmpeg-$ffmpeg_version.tar.xz"
x264_archive="x264-$x264_commit.tar.gz"
ffmpeg_hash=1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433
x264_hash=cd71a7515b0e9a012e1ac9b1f8415bebcaf6fc97d4db32286642ac4c0fbe24f9

verify_source() {
    local path="$1" expected="$2"
    if command -v sha256sum >/dev/null; then
        printf '%s  %s\n' "$expected" "$path" | sha256sum -c -
    else
        printf '%s  %s\n' "$expected" "$path" | shasum -a 256 -c -
    fi
}

get_source() {
    local archive="$1" url="$2" hash="$3" destination="$output/sources/$1"
    if [[ ! -f "$destination" ]]; then
        if [[ -f "$script_dir/$archive" ]]; then
            cp "$script_dir/$archive" "$destination.part"
        else
            curl --fail --silent --show-error --location --retry 3 --retry-all-errors \
                --connect-timeout 10 --max-time 120 "$url" -o "$destination.part"
        fi
        verify_source "$destination.part" "$hash"
        mv "$destination.part" "$destination"
    fi
    verify_source "$destination" "$hash"
}

get_source "$ffmpeg_archive" "https://www.ffmpeg.org/releases/$ffmpeg_archive" "$ffmpeg_hash"
get_source "$x264_archive" "https://codeload.github.com/mirror/x264/tar.gz/$x264_commit" "$x264_hash"

scratch="$(mktemp -d "$output/compile.XXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
prefix="$scratch/install"
tar -xf "$output/sources/$ffmpeg_archive" -C "$scratch"
tar -xf "$output/sources/$x264_archive" -C "$scratch"

x264_dir="$scratch/x264-$x264_commit"
ffmpeg_dir="$scratch/ffmpeg-$ffmpeg_version"
jobs="${BUILD_JOBS:-$(getconf _NPROCESSORS_ONLN || printf '4')}"
suffix=
x264_options=(--enable-static --disable-cli --disable-opencl --disable-avs
    --disable-swscale --disable-lavf --disable-ffms)
ffmpeg_options=(--enable-static --disable-shared --disable-autodetect
    --enable-gpl --enable-version3 --enable-libx264 --pkg-config-flags=--static
    --disable-ffplay --disable-doc --disable-debug)
case "$(uname -s)" in
    Darwin)
        export MACOSX_DEPLOYMENT_TARGET=15.0
        x264_options+=(--enable-pic)
        ;;
    MSYS*|MINGW*|UCRT*)
        suffix=.exe
        jobs="${BUILD_JOBS:-${NUMBER_OF_PROCESSORS:-4}}"
        x264_options+=(--host=x86_64-w64-mingw32)
        ffmpeg_options+=(--target-os=mingw32 --arch=x86_64 --disable-pthreads --extra-ldflags=-static)
        ;;
esac

(
    cd "$x264_dir"
    ./configure --prefix="$prefix" "${x264_options[@]}"
    make -j"$jobs"
    make install-lib-static
)
(
    cd "$ffmpeg_dir"
    PKG_CONFIG_PATH= PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig" ./configure \
        --prefix="$prefix" "${ffmpeg_options[@]}"
    make -j"$jobs" "ffmpeg$suffix" "ffprobe$suffix"
)

for program in ffmpeg ffprobe; do
    cp "$ffmpeg_dir/$program$suffix" "$output/bin/$program$suffix"
done
cp "$ffmpeg_dir/COPYING.GPLv3" "$output/notices/GPL-3.0.txt"
cp "$ffmpeg_dir/LICENSE.md" "$output/notices/FFmpeg-LICENSE.md"
cp "$x264_dir/COPYING" "$output/notices/x264-COPYING.txt"
{
    printf 'FFmpeg source: %s\nSHA-256: %s\n\n' "$ffmpeg_archive" "$ffmpeg_hash"
    printf 'x264 source: %s\nSHA-256: %s\n\n' "$x264_commit" "$x264_hash"
    printf 'Build host: %s %s\n' "$(uname -s)" "$(uname -m)"
    cc --version
    printf '\n'
    "$output/bin/ffmpeg$suffix" -version
    "$output/bin/ffmpeg$suffix" -hide_banner -L 2>&1
} > "$output/notices/build-info.txt"
