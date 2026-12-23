FROM ghcr.io/getarcaneapp/agent:v3.4.2@sha256:6696f9f00b7ba1a5743bcfb1f1b01b080980b3f60abe6621c2e4194c9ea30536 AS upstream

FROM ghcr.io/home-assistant/base:3.24@sha256:5021aac8a4b7f2a1397e23a9749dfe9f736463ffa471df6b200216c68d530fe6
WORKDIR /app
COPY --from=upstream /app/arcane-agent /app/arcane-agent
RUN ln -s /data /app/data
COPY rootfs /
RUN chmod a+x /etc/services.d/arcane-agent/run /etc/services.d/arcane-agent/finish
