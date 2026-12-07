FROM eclipse-temurin:17-jdk-jammy

ARG JUNIT_VERSION=1.10.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && mkdir -p /opt/junit \
    && curl -fsSL \
       "https://repo.maven.apache.org/maven2/org/junit/platform/junit-platform-console-standalone/${JUNIT_VERSION}/junit-platform-console-standalone-${JUNIT_VERSION}.jar" \
       -o /opt/junit/junit-platform-console-standalone.jar \
    && apt-get purge -y curl \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

ENV JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=1 -XX:-UsePerfData -Xmx128m"

USER 65534:65534

CMD ["java", "-version"]