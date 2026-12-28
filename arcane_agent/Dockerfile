FROM ghcr.io/getarcaneapp/agent:v3.5.0@sha256:7cbbc527f375cc85f09f609efd740096d6e64bc896ccb35750282b7f0d46c760 AS upstream

FROM ghcr.io/home-assistant/base:3.24@sha256:5021aac8a4b7f2a1397e23a9749dfe9f736463ffa471df6b200216c68d530fe6
WORKDIR /app
COPY --from=upstream /app/arcane-agent /app/arcane-agent
RUN ln -s /data /app/data
COPY rootfs /
RUN chmod a+x /etc/services.d/arcane-agent/run /etc/services.d/arcane-agent/finish
