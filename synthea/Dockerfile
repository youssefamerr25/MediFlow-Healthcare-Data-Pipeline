# Generates Synthea CSV data inside Docker - no Java needed on your computer.
# Synthea requires Java 17+ (see the Synthea README). Multi-arch base image.
FROM eclipse-temurin:17-jre-jammy

ARG SYNTHEA_JAR_URL=https://github.com/synthetichealth/synthea/releases/download/master-branch-latest/synthea-with-dependencies.jar
ADD ${SYNTHEA_JAR_URL} /opt/synthea/synthea-with-dependencies.jar
COPY generate.sh /opt/synthea/generate.sh

WORKDIR /opt/synthea
ENV JAVA_TOOL_OPTIONS="-Xmx2g"
# Output goes to /output (bind-mounted to ./data/raw by docker-compose.yml)
ENTRYPOINT ["bash", "/opt/synthea/generate.sh"]
