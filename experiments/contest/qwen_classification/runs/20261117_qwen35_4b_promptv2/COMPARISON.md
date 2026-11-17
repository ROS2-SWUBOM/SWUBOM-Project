# Qwen 패키지 분류 실행 결과 — qwen3.5:4b (프롬프트 v2)

실행 2026-11-17T20:24:18.506384+09:00 ~ 2026-11-17T20:34:42.576392+09:00 (624.1초), 커밋 `6c348a1`

> **이 문서의 점수는 실행 당시 로드한 정답 파일 기준이다.** `package.xml` 의 `condition` 이 거짓이어서 ROS 2 Humble 빌드에서는 의존성으로 치지 않는 키가 섞여 있다. 키 집합을 나눈 최종 수치는 [`../FINAL_TABLES.md`](../FINAL_TABLES.md) 를 봐야 한다. 여기서는 키마다의 입력·출력·근거(§4·§5)를 보면 된다.

## 1. 실행 조건

| 항목 | 값 |
| --- | --- |
| 모델 | `qwen3.5:4b` (4.2B, Q4_K_M, gguf) |
| 런타임 | ollama 0.40.16 @ http://127.0.0.1:11435 |
| 분류 코드 | `ros2_sbom/resolver/unknown_dependency_classifier.py::classify_dependency` (코드 수정 없음) |
| 프롬프트 | v2 — `tools_contest/run_qwen_classification.py::PROMPT_V2_SYSTEM` |
| 규칙 신뢰도 임계값 | 0.75 (미만이면 LLM 위임) |
| 디코딩 | temperature 0, seed 0, num_ctx 4096, num_predict 512, think False |
| 장비 | Linux-6.8.0-138-generic-x86_64-with-glibc2.35, CPU 4코어, Python 3.10.12 |
| 입력 | `experiments/contest/qwen_classification/inputs/unresolved_keys.json` |
| 정답 | `experiments/contest/qwen_classification/inputs/ground_truth.json` |

## 2. 규칙만 vs 규칙+Qwen

| 지표 | 규칙만 | 규칙 + Qwen |
| --- | ---: | ---: |
| 생태계 정확도 | 24/30 = 80.0% | 6/30 = 20.0% |
| 정규화 이름 정확도 | 26/30 = 86.7% | 25/30 = 83.3% |
| unknown 으로 남은 건수 | 5 | 20 |
| LLM 호출 실패(llm_error) | 0 | 0 |

정답 생태계별 정확도

| 정답 생태계 | 건수 | 규칙만 | 규칙 + Qwen |
| --- | ---: | ---: | ---: |
| apt | 3 | 0/3 = 0.0% | 0/3 = 0.0% |
| pip | 2 | 1/2 = 50.0% | 2/2 = 100.0% |
| ros | 25 | 23/25 = 92.0% | 4/25 = 16.0% |

전체 30건 중 규칙 신뢰도가 임계값에 못 미쳐 Qwen 에 위임된 키는 **29건**이다.

## 3. 판정이 달라진 키

| 키 | 규칙만 | 규칙 + Qwen | 정답 | 방향 |
| --- | --- | --- | --- | --- |
| `catkin` | unknown/catkin@0.00 | ros/catkin@0.95 | ros/catkin | 교정 |
| `gz-msgs10` | unknown/gz-msgs10@0.00 | pip/gz-msgs@0.95 | apt/libgz-msgs10-dev | 변경(정오 동일) |
| `gz-sim8` | unknown/gz-sim8@0.00 | pip/gz-sim8@0.95 | apt/libgz-sim8-dev | 변경(정오 동일) |
| `gz-transport13` | unknown/gz-transport13@0.00 | pip/gz-transport@0.95 | apt/libgz-transport13-dev | 변경(정오 동일) |
| `message_runtime` | ros/message_runtime@0.55 | unknown/message_runtime@0.10 | ros/message_runtime | 개악 |
| `micro_ros_agent` | ros/micro_ros_agent@0.55 | unknown/micro_ros_agent@0.50 | ros/micro_ros_agent | 개악 |
| `python3-pycollada` | apt/python3-pycollada@0.60 | pip/pycollada@0.95 | pip/pycollada | 교정 |
| `ros2_aruco_interfaces` | ros/ros2_aruco_interfaces@0.55 | ros/aruco_interfaces@0.95 | ros/ros2_aruco_interfaces | 이름만 변경 |
| `ros2_control_demo_example_1` | ros/ros2_control_demo_example_1@0.55 | unknown/ros2_control_demo_example_1@0.50 | ros/ros2_control_demo_example_1 | 개악 |
| `ros2_control_demo_example_10` | ros/ros2_control_demo_example_10@0.55 | unknown/ros2_control_demo_example_10@0.50 | ros/ros2_control_demo_example_10 | 개악 |
| `ros2_control_demo_example_11` | ros/ros2_control_demo_example_11@0.55 | unknown/ros2_control_demo_example_11@0.50 | ros/ros2_control_demo_example_11 | 개악 |
| `ros2_control_demo_example_12` | ros/ros2_control_demo_example_12@0.55 | unknown/ros2_control_demo_example_12@0.50 | ros/ros2_control_demo_example_12 | 개악 |
| `ros2_control_demo_example_13` | ros/ros2_control_demo_example_13@0.55 | unknown/ros2_control_demo_example_13@0.50 | ros/ros2_control_demo_example_13 | 개악 |
| `ros2_control_demo_example_14` | ros/ros2_control_demo_example_14@0.55 | unknown/ros2_control_demo_example_14@0.50 | ros/ros2_control_demo_example_14 | 개악 |
| `ros2_control_demo_example_15` | ros/ros2_control_demo_example_15@0.55 | unknown/ros2_control_demo_example_15@0.00 | ros/ros2_control_demo_example_15 | 개악 |
| `ros2_control_demo_example_2` | ros/ros2_control_demo_example_2@0.55 | unknown/ros2_control_demo_example_2@0.10 | ros/ros2_control_demo_example_2 | 개악 |
| `ros2_control_demo_example_3` | ros/ros2_control_demo_example_3@0.55 | unknown/ros2_control_demo_example_3@0.50 | ros/ros2_control_demo_example_3 | 개악 |
| `ros2_control_demo_example_4` | ros/ros2_control_demo_example_4@0.55 | unknown/ros2_control_demo_example_4@0.10 | ros/ros2_control_demo_example_4 | 개악 |
| `ros2_control_demo_example_5` | ros/ros2_control_demo_example_5@0.55 | unknown/ros2_control_demo_example_5@0.10 | ros/ros2_control_demo_example_5 | 개악 |
| `ros2_control_demo_example_6` | ros/ros2_control_demo_example_6@0.55 | unknown/ros2_control_demo_example_6@0.10 | ros/ros2_control_demo_example_6 | 개악 |
| `ros2_control_demo_example_7` | ros/ros2_control_demo_example_7@0.55 | unknown/ros2_control_demo_example_7@0.10 | ros/ros2_control_demo_example_7 | 개악 |
| `ros2_control_demo_example_8` | ros/ros2_control_demo_example_8@0.55 | unknown/ros2_control_demo_example_8@0.10 | ros/ros2_control_demo_example_8 | 개악 |
| `ros2_control_demo_example_9` | ros/ros2_control_demo_example_9@0.55 | unknown/ros2_control_demo_example_9@0.10 | ros/ros2_control_demo_example_9 | 개악 |
| `ros2_control_demo_test_utils` | ros/ros2_control_demo_test_utils@0.55 | unknown/ros2_control_demo_test_utils@0.10 | ros/ros2_control_demo_test_utils | 개악 |
| `rosidl_pycommon` | ros/rosidl_pycommon@0.55 | pip/rosidl_pycommon@0.95 | ros/rosidl_pycommon | 개악 |
| `smart_diffbot_msgs` | ros/smart_diffbot_msgs@0.55 | unknown/unknown@0.10 | ros/smart_diffbot_msgs | 개악 |

## 4. 입력 → 모델 출력 → 정답

`method` 가 `rule` 이면 규칙이 임계값을 넘어 Qwen 을 호출하지 않은 키다.

| 키 | 요청한 패키지 | 규칙 | Qwen 출력 (생태계/이름/신뢰도) | 정답 | 일치 | 지연 |
| --- | --- | --- | --- | --- | :-: | ---: |
| `catkin` | depthai, foxglove_msgs, behaviortree_cp… | unknown@0.00 | ros / `catkin` / 0.95 | ros / `catkin` | O | 16.2s |
| `gz-msgs10` | ros_gz_sim, ros_gz_bridge | unknown@0.00 | pip / `gz-msgs` / 0.95 | apt / `libgz-msgs10-dev` | X | 22.6s |
| `gz-sim8` | ros_gz_sim, gz_ros2_control | unknown@0.00 | pip / `gz-sim8` / 0.95 | apt / `libgz-sim8-dev` | X | 19.2s |
| `gz-transport13` | ros_gz_sim, ros_gz_bridge | unknown@0.00 | pip / `gz-transport` / 0.95 | apt / `libgz-transport13-dev` | X | 17.0s |
| `message_generation` | foxglove_msgs | ros@0.55 | ros / `message_generation` / 0.95 | ros / `message_generation` | O | 18.3s |
| `message_runtime` | foxglove_msgs | ros@0.55 | unknown / `message_runtime` / 0.10 | ros / `message_runtime` | X | 20.7s |
| `micro_ros_agent` | linorobot2_bringup | ros@0.55 | unknown / `micro_ros_agent` / 0.50 | ros / `micro_ros_agent` | X | 19.6s |
| `python3-opencv-contrib-python` | linorobot2_gazebo | pip@0.80 | — (LLM 미호출) | pip / `opencv-contrib-python` | O | — |
| `python3-pycollada` | linorobot2_gazebo | apt@0.60 | pip / `pycollada` / 0.95 | pip / `pycollada` | O | 18.6s |
| `ros2_aruco_interfaces` | smart_diffbot_navigation, smart_diffbot… | ros@0.55 | ros / `aruco_interfaces` / 0.95 | ros / `ros2_aruco_interfaces` | O | 19.7s |
| `ros2_control_demo_description` | ros2_control_demo_example_10, ros2_cont… | ros@0.55 | ros / `ros2_control_demo_description` / 0.95 | ros / `ros2_control_demo_description` | O | 17.7s |
| `ros2_control_demo_example_1` | ros2_control_demo_example_15, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_1` / 0.50 | ros / `ros2_control_demo_example_1` | X | 25.7s |
| `ros2_control_demo_example_10` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_10` / 0.50 | ros / `ros2_control_demo_example_10` | X | 22.2s |
| `ros2_control_demo_example_11` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_11` / 0.50 | ros / `ros2_control_demo_example_11` | X | 25.7s |
| `ros2_control_demo_example_12` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_12` / 0.50 | ros / `ros2_control_demo_example_12` | X | 23.7s |
| `ros2_control_demo_example_13` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_13` / 0.50 | ros / `ros2_control_demo_example_13` | X | 26.1s |
| `ros2_control_demo_example_14` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_14` / 0.50 | ros / `ros2_control_demo_example_14` | X | 22.9s |
| `ros2_control_demo_example_15` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_15` / 0.00 | ros / `ros2_control_demo_example_15` | X | 25.0s |
| `ros2_control_demo_example_2` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_2` / 0.10 | ros / `ros2_control_demo_example_2` | X | 24.3s |
| `ros2_control_demo_example_3` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_3` / 0.50 | ros / `ros2_control_demo_example_3` | X | 21.5s |
| `ros2_control_demo_example_4` | ros2_control_demo_example_13, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_4` / 0.10 | ros / `ros2_control_demo_example_4` | X | 21.6s |
| `ros2_control_demo_example_5` | ros2_control_demo_example_15, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_5` / 0.10 | ros / `ros2_control_demo_example_5` | X | 24.6s |
| `ros2_control_demo_example_6` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_6` / 0.10 | ros / `ros2_control_demo_example_6` | X | 21.9s |
| `ros2_control_demo_example_7` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_7` / 0.10 | ros / `ros2_control_demo_example_7` | X | 20.4s |
| `ros2_control_demo_example_8` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_8` / 0.10 | ros / `ros2_control_demo_example_8` | X | 21.4s |
| `ros2_control_demo_example_9` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_9` / 0.10 | ros / `ros2_control_demo_example_9` | X | 25.6s |
| `ros2_control_demo_test_utils` | ros2_control_demo_example_1 | ros@0.55 | unknown / `ros2_control_demo_test_utils` / 0.10 | ros / `ros2_control_demo_test_utils` | X | 22.7s |
| `rosidl_pycommon` | rosidl_generator_rs | ros@0.55 | pip / `rosidl_pycommon` / 0.95 | ros / `rosidl_pycommon` | X | 17.6s |
| `roslib` | behaviortree_cpp_v3 | unknown@0.00 | unknown / `roslib` / 0.50 | ros / `roslib` | X | 20.8s |
| `smart_diffbot_msgs` | smart_diffbot_navigation | ros@0.55 | unknown / `unknown` / 0.10 | ros / `smart_diffbot_msgs` | X | 20.9s |

## 5. 모델이 제시한 근거

| 키 | 판정 | 모델이 쓴 근거 |
| --- | --- | --- |
| `catkin` | ros | The key 'catkin' is the canonical name for the Catkin build system, which is a core component of the ROS ecosystem (specifically ROS 1 and historically used in ROS 2 workspaces). It is not a Python p… |
| `gz-msgs10` | pip | The key 'gz-msgs10' follows the naming convention of ROS 2 packages (e.g., gz-sensors, gz-transport), but the specific suffix '10' and the context of being required by `ros_gz_sim` and `ros_gz_bridge… |
| `gz-sim8` | pip | The key 'gz-sim8' follows the naming convention of a ROS 2 package (prefix 'gz-', version suffix), but it is absent from standard rosdep sources because it is distributed via its own upstream reposit… |
| `gz-transport13` | pip | The key 'gz-transport13' follows the naming convention of the Gazebo Transport library, which is a Python package distributed via PyPI (package name: gz-transport). The suffix '13' likely indicates a… |
| `message_generation` | ros | [rule: ros@0.55] The key 'message_generation' is a standard ROS 2 dependency used to generate C++ code for message definitions (e.g., from .msg files). It corresponds to the `rosidl_generator_cpp` pa… |
| `message_runtime` | unknown | [rule: ros@0.55] The key 'message_runtime' does not match standard naming conventions for major ecosystems. It is not a known PyPI package (no equivalent to `message-runtime` or similar), nor a commo… |
| `micro_ros_agent` | unknown | [rule: ros@0.55] The key 'micro_ros_agent' does not match standard naming conventions for major ecosystems. It is not a known PyPI package (no equivalent on pypi.org), nor is it a standard Debian/Ubu… |
| `python3-pycollada` | pip | [rule: apt@0.60] The key 'python3-pycollada' follows the standard rosdep convention for Python packages (prefixing with 'python3-'). The upstream project is Pycollada, a popular Python library for lo… |
| `ros2_aruco_interfaces` | ros | [rule: ros@0.55] The key 'ros2_aruco_interfaces' follows the standard ROS 2 rosdep naming convention (prefixing with 'ros2_' and using underscores instead of hyphens). The suffix '_interfaces' is a s… |
| `ros2_control_demo_description` | ros | [rule: ros@0.55] The key 'ros2_control_demo_description' follows the standard ROS 2 package naming convention (prefix 'ros2_' followed by a descriptive name). It refers to a specific demo description… |
| `ros2_control_demo_example_1` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_1' follows a naming convention typical of ROS 2 packages (e.g., starting with 'ros2_', containing underscores, and resembling a demo package name).… |
| `ros2_control_demo_example_10` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_10' does not follow standard naming conventions for major ecosystems. It lacks the typical 'py-' prefix or versioning seen in PyPI packages, nor th… |
| `ros2_control_demo_example_11` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_11' follows a naming convention typical of ROS 2 packages (starting with 'ros2_', using underscores, and resembling a demo package name). However, … |
| `ros2_control_demo_example_12` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_12' does not follow standard naming conventions for major ecosystems. It lacks the typical 'python-' prefix or versioning seen in PyPI packages, no… |
| `ros2_control_demo_example_13` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_13' follows a naming convention typical of ROS 2 packages (starting with 'ros2_', using underscores, and resembling a demo package name). However, … |
| `ros2_control_demo_example_14` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_14' follows a naming convention typical of ROS 2 packages (starting with 'ros2_', using underscores, and resembling a demo package name). However, … |
| `ros2_control_demo_example_15` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_15' does not follow standard naming conventions for PyPI packages (which typically use underscores and avoid starting with 'ros2_' unless it's a sp… |
| `ros2_control_demo_example_2` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_2' does not follow standard naming conventions for major ecosystems. It lacks the typical 'python-' prefix or versioning seen in PyPI packages, nor… |
| `ros2_control_demo_example_3` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_3' follows a naming convention typical of ROS 2 packages (starting with 'ros2_', using underscores, and resembling a demo package name). However, t… |
| `ros2_control_demo_example_4` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_4' follows a naming convention typical of ROS 2 packages (prefixed with 'ros2_', containing underscores, and resembling a demo package name). Howev… |
| `ros2_control_demo_example_5` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_5' follows a naming convention typical of ROS 2 packages (e.g., starting with 'ros2_', using underscores for separation). However, the specific nam… |
| `ros2_control_demo_example_6` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_6' does not follow standard naming conventions for major ecosystems. It lacks the typical 'python-' prefix or versioning seen in PyPI packages, nor… |
| `ros2_control_demo_example_7` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_7' does not follow standard naming conventions for major ecosystems. It lacks the typical 'python-' prefix or versioning seen in PyPI packages, nor… |
| `ros2_control_demo_example_8` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_8' does not follow standard naming conventions for major ecosystems. It lacks the typical 'python-' prefix or versioning seen in PyPI packages, nor… |
| `ros2_control_demo_example_9` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_9' does not follow standard naming conventions for major ecosystems. It lacks the typical hyphenated lowercase style of PyPI packages (e.g., ros2-c… |
| `ros2_control_demo_test_utils` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_test_utils' follows the naming convention of ROS 2 packages (prefix 'ros2_', hyphenated components). However, it is highly likely that this is a custom or … |
| `rosidl_pycommon` | pip | [rule: ros@0.55] The key 'rosidl_pycommon' follows the naming convention of Python packages (lowercase with underscores) and corresponds to a specific package in the ROS 2 ecosystem that provides Pyt… |
| `roslib` | unknown | The key 'roslib' is not a standard ROS package name (which typically start with 'rcl', 'std_msgs', etc.), nor is it a common PyPI or Apt package name. While 'roslib' sounds like it could be a Python … |
| `smart_diffbot_msgs` | unknown | [rule: ros@0.55] The key 'smart_diffbot_msgs' follows the standard ROS 2 naming convention for message packages (suffix '_msgs'). However, the absence from rosdep base.yaml, python.yaml, and rosdistr… |

## 7. 산출물

- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv2/run_meta.json` (2,029 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv2/arm_rule_only.json` (17,522 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv2/arm_rule_plus_qwen.json` (25,230 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv2/model_io.json` (100,529 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv2/flips.json` (5,689 bytes)

