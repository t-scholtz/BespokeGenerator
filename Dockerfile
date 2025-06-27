FROM ubuntu:latest

RUN apt-get update && apt-get upgrade -y

# Install common tools
RUN apt-get install -y wget tar bash build-essential python3 git

# Set working directory
WORKDIR /opt

# Download the OSS CAD Suite (Pick your architecture)
# ARM64:
RUN wget https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2025-06-16/oss-cad-suite-linux-arm64-20250616.tgz
# x86_64 
# RUN wget https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2025-06-16/oss-cad-suite-linux-x64-20250616.tgz

# Extract the suite
RUN tar -xzf oss-cad-suite-linux-*-20250616.tgz && rm oss-cad-suite-linux-*-20250616.tgz

# Set up the environment
ENV OSSCAD_HOME=/opt/oss-cad-suite
ENV PATH=$OSSCAD_HOME/bin:$PATH


# Install via `xpack` which includes RV32 support
apt install npm nodejs -y  # Required for xpm
npm install --global xpm
xpm install --global @xpack-dev-tools/riscv-none-elf-gcc

export PATH="/root/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/14.2.0-3.1/.content/bin:$PATH"

# Get icaurs
apt install iverilog
apt install openjdk-21-jdk


# Set default workdir
WORKDIR /workspace

# Default command to stay in interactive shell
CMD ["/bin/bash"]
