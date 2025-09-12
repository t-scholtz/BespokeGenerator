FROM ubuntu:latest

# Update and install common tools
RUN apt-get update && apt-get upgrade -y && \
    apt-get install -y wget tar bash build-essential python3 git npm nodejs iverilog openjdk-21-jdk && \
    rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /opt

# Download the OSS CAD Suite (x86_64 shown; uncomment ARM64 if needed)
# RUN wget https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2025-06-16/oss-cad-suite-linux-arm64-20250616.tgz
RUN wget https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2025-06-16/oss-cad-suite-linux-x64-20250616.tgz

# Extract the suite and clean up
RUN tar -xzf oss-cad-suite-linux-*-20250616.tgz && rm oss-cad-suite-linux-*-20250616.tgz

# Set OSS CAD Suite env
ENV OSSCAD_HOME=/opt/oss-cad-suite
ENV PATH=$OSSCAD_HOME/bin:$PATH

# Install xPack RISC-V GCC via npm/xpm
RUN npm install --global xpm && \
    xpm install --global @xpack-dev-tools/riscv-none-elf-gcc

# Add xPack toolchain to PATH in environment and bashrc
ENV XPACK_HOME=/root/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/14.2.0-3.1/.content
ENV PATH=$XPACK_HOME/bin:$PATH

# Ensure paths are available in interactive shells
RUN echo 'export OSSCAD_HOME=/opt/oss-cad-suite' >> /root/.bashrc && \
    echo 'export PATH=$OSSCAD_HOME/bin:$PATH' >> /root/.bashrc && \
    echo 'export XPACK_HOME=/root/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/14.2.0-3.1/.content' >> /root/.bashrc && \
    echo 'export PATH=$XPACK_HOME/bin:$PATH' >> /root/.bashrc

# Set default working directory
WORKDIR /workspace

# Default command
CMD ["/bin/bash"]
