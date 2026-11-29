# NFS directory removal
Image: `ghcr.io/sashasimkin/rclone-nfs-rmdir:v1.76.0-nfs-notempty.1` (Linux AMD64 and ARM64).

Jellyfin's recursive delete calls `.NET Directory.Delete`. On Unix, .NET first
tries `rmdir` and traverses the children after `ENOTEMPTY`. The stock rclone
NFS server returns NFS status 5 (`IO`) for that call, so Jellyfin aborts
with `Input/output error`. See the
[.NET implementation](https://github.com/dotnet/runtime/blob/main/src/libraries/System.Private.CoreLib/src/System/IO/FileSystem.Unix.cs)
and [go-nfs removal handler](https://github.com/willscott/go-nfs/blob/v0.0.4/nfs_onremove.go).

This build maps rclone's nonempty-directory error to NFS status 66
(`NOTEMPTY`) and preserves that status in go-nfs. Other removal errors
retain their existing behavior. Drop both patches when the upstream image
passes the same check.

## Build and test

From this directory, build a local image and test a disposable directory:

```sh
docker build -t rclone-nfs-notempty:local .
fixture=$(mktemp -d)
mkdir "$fixture/series"
touch "$fixture/series/episode" "$fixture/keep"
container=$(docker run -d --rm -p 127.0.0.1::2049 -v "$fixture:/fixture" \
  rclone-nfs-notempty:local serve nfs /fixture --addr :2049 \
  --vfs-cache-mode writes --nfs-cache-type memory)
port=$(docker port "$container" 2049/tcp | cut -d: -f2)
python3 check_rmdir.py "$port" 66
docker stop "$container"
```

Use status `5` with the stock image to reproduce the problem. The fixed case
also verifies that the file and directory can be removed and a sibling remains.

## Licensing

The image contains rclone (MIT) and go-nfs (Apache-2.0). See
[the upstream license texts](LICENSES).
