# ── Stage A: ROS2 Humble 기반 ─────────────────────────────────
FROM osrf/ros:humble-desktop AS base

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]

RUN apt-get update && apt-get install -y \
    curl wget git \
    python3-pip python3-venv \
    apt-transport-https gnupg \
  && rosdep init || true \
  && rosdep update \
  && rm -rf /var/lib/apt/lists/*

# ── Stage B: 스캔 도구 ────────────────────────────────────────
FROM base AS tools

RUN curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh \
      | sh -s -- -b /usr/local/bin

RUN curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh \
      | sh -s -- -b /usr/local/bin

RUN wget -qO - https://aquasecurity.github.io/trivy-repo/deb/public.key \
      | gpg --dearmor \
      | tee /usr/share/keyrings/trivy.gpg > /dev/null \
  && echo "deb [signed-by=/usr/share/keyrings/trivy.gpg] \
      https://aquasecurity.github.io/trivy-repo/deb generic main" \
      | tee /etc/apt/sources.list.d/trivy.list \
  && apt-get update && apt-get install -y trivy \
  && rm -rf /var/lib/apt/lists/*

# ── Stage C: Python 의존성 ────────────────────────────────────
FROM tools AS python-deps

WORKDIR /app
COPY requirements.txt .

RUN python3 -m venv /app/.venv \
  && /app/.venv/bin/pip install --no-cache-dir --upgrade pip \
  && /app/.venv/bin/pip install --no-cache-dir -r requirements.txt

# ── Stage D: Nav2 소스 클론 + 빌드 ───────────────────────────
FROM python-deps AS nav2-build

SHELL ["/bin/bash", "-c"]

RUN mkdir -p /ros2_ws/src \
  && git clone https://github.com/ros-navigation/navigation2 \
       --branch humble --depth 1 \
       /ros2_ws/src/navigation2

WORKDIR /ros2_ws

# apt 캐시 복구 + rosdep 의존성 설치 (base에서 날린 apt 목록 재생성 필요)
RUN apt-get update \
  && rosdep update \
  && source /opt/ros/humble/setup.bash \
  && rosdep install --from-paths src --ignore-src -r -y \
  && rm -rf /var/lib/apt/lists/*

# colcon 빌드 (메모리 압박 방지: sequential executor)
RUN source /opt/ros/humble/setup.bash \
  && colcon build \
       --symlink-install \
       --executor sequential \
       --packages-up-to \
           nav2_amcl \
           nav2_planner \
           nav2_controller \
           nav2_lifecycle_manager \
           nav2_map_server \
           nav2_bt_navigator

# ── Stage E: 최종 실행 이미지 ─────────────────────────────────
FROM nav2-build AS runtime

SHELL ["/bin/bash", "-c"]

WORKDIR /app
COPY --from=python-deps /app/.venv /app/.venv
COPY ros2_sbom/ /app/ros2_sbom/
COPY config/ /app/config/
COPY data/ /app/data/
COPY pyproject.toml /app/pyproject.toml
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV PATH="/app/.venv/bin:$PATH"
ENV ROS_WS=/ros2_ws
ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
