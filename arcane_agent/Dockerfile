FROM ghcr.io/getarcaneapp/agent:v3.5.1@sha256:91778d6d9c3ff1c2c7b820e10132c7d5b2d32e25daacaf6a272eac6527ae6a70 AS upstream

FROM ghcr.io/home-assistant/base:3.24@sha256:5021aac8a4b7f2a1397e23a9749dfe9f736463ffa471df6b200216c68d530fe6
WORKDIR /app
COPY --from=upstream /app/arcane-agent /app/arcane-agent
RUN ln -s /data /app/data
COPY rootfs /
RUN chmod a+x /etc/services.d/arcane-agent/run /etc/services.d/arcane-agent/finish
