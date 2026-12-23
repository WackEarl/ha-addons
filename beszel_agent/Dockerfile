FROM henrygd/beszel-agent:0.21.2@sha256:343254226ae57a5cc6f8c23c755b1464730aba2abc7043116a2e222711ec6e1a AS upstream

FROM ghcr.io/home-assistant/base:3.24@sha256:5021aac8a4b7f2a1397e23a9749dfe9f736463ffa471df6b200216c68d530fe6
COPY --from=upstream /agent /usr/local/bin/beszel-agent
RUN mkdir -p /var/lib && ln -s /data /var/lib/beszel-agent
COPY rootfs /
RUN chmod a+x /etc/services.d/beszel-agent/run /etc/services.d/beszel-agent/finish

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["nc", "-z", "127.0.0.1", "45876"]
