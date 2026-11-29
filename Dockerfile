FROM --platform=$BUILDPLATFORM golang:1.26-bookworm@sha256:23ce71337b726608afb1bc00986e630a05034a87a87ea1fc2cd1ae5cf33387eb AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
RUN git clone --depth 1 --branch v1.76.0 https://github.com/rclone/rclone.git rclone \
    && test "$(git -C rclone rev-parse HEAD)" = e982ff36668f5130d94b4f70409babb3d964df42 \
    && git clone --depth 1 --branch v0.0.4 https://github.com/willscott/go-nfs.git go-nfs \
    && test "$(git -C go-nfs rev-parse HEAD)" = 209a01f82ba9283bb36ec312d3908210b0b1cc89
COPY rclone-notempty.patch go-nfs-status.patch /src/
WORKDIR /src/rclone
RUN git apply /src/rclone-notempty.patch \
    && git -C /src/go-nfs apply /src/go-nfs-status.patch \
    && go mod edit -replace github.com/willscott/go-nfs=/src/go-nfs
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" \
    go build -ldflags '-X github.com/rclone/rclone/fs.Version=v1.76.0-nfs-notempty.1' -o /rclone .

FROM rclone/rclone:1.76.0@sha256:7cbeec24a44f206067597c0368be4de90ae19a64d5113c7d1938bd737a81e466
COPY --from=build /rclone /usr/local/bin/rclone
LABEL org.opencontainers.image.source="https://github.com/sashasimkin/rclone-nfs-rmdir"
