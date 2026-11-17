# Qwen 패키지 분류 실행 결과 — qwen3.5:4b (프롬프트 v1)

실행 2026-11-17T20:17:04.131442+09:00 ~ 2026-11-17T20:24:18.435201+09:00 (434.3초), 커밋 `6c348a1`

> **이 문서의 점수는 실행 당시 로드한 정답 파일 기준이다.** `package.xml` 의 `condition` 이 거짓이어서 ROS 2 Humble 빌드에서는 의존성으로 치지 않는 키가 섞여 있다. 키 집합을 나눈 최종 수치는 [`../FINAL_TABLES.md`](../FINAL_TABLES.md) 를 봐야 한다. 여기서는 키마다의 입력·출력·근거(§4·§5)를 보면 된다.

## 1. 실행 조건

| 항목 | 값 |
| --- | --- |
| 모델 | `qwen3.5:4b` (4.2B, Q4_K_M, gguf) |
| 런타임 | ollama 0.40.16 @ http://127.0.0.1:11435 |
| 분류 코드 | `ros2_sbom/resolver/unknown_dependency_classifier.py::classify_dependency` (코드 수정 없음) |
| 프롬프트 | v1 — `ros2_sbom/resolver/unknown_dependency_classifier.py::LLM_SYSTEM_PROMPT` |
| 규칙 신뢰도 임계값 | 0.75 (미만이면 LLM 위임) |
| 디코딩 | temperature 0, seed 0, num_ctx 4096, num_predict 512, think False |
| 장비 | Linux-6.8.0-138-generic-x86_64-with-glibc2.35, CPU 4코어, Python 3.10.12 |
| 입력 | `experiments/contest/qwen_classification/inputs/unresolved_keys.json` |
| 정답 | `experiments/contest/qwen_classification/inputs/ground_truth.json` |

## 2. 규칙만 vs 규칙+Qwen

| 지표 | 규칙만 | 규칙 + Qwen |
| --- | ---: | ---: |
| 생태계 정확도 | 24/30 = 80.0% | 2/30 = 6.7% |
| 정규화 이름 정확도 | 26/30 = 86.7% | 27/30 = 90.0% |
| unknown 으로 남은 건수 | 5 | 28 |
| LLM 호출 실패(llm_error) | 0 | 0 |

정답 생태계별 정확도

| 정답 생태계 | 건수 | 규칙만 | 규칙 + Qwen |
| --- | ---: | ---: | ---: |
| apt | 3 | 0/3 = 0.0% | 0/3 = 0.0% |
| pip | 2 | 1/2 = 50.0% | 2/2 = 100.0% |
| ros | 25 | 23/25 = 92.0% | 0/25 = 0.0% |

전체 30건 중 규칙 신뢰도가 임계값에 못 미쳐 Qwen 에 위임된 키는 **29건**이다.

## 3. 판정이 달라진 키

| 키 | 규칙만 | 규칙 + Qwen | 정답 | 방향 |
| --- | --- | --- | --- | --- |
| `message_generation` | ros/message_generation@0.55 | unknown/message_generation@0.95 | ros/message_generation | 개악 |
| `message_runtime` | ros/message_runtime@0.55 | unknown/message_runtime@0.95 | ros/message_runtime | 개악 |
| `micro_ros_agent` | ros/micro_ros_agent@0.55 | unknown/micro_ros_agent@0.10 | ros/micro_ros_agent | 개악 |
| `python3-pycollada` | apt/python3-pycollada@0.60 | pip/pycollada@0.95 | pip/pycollada | 교정 |
| `ros2_aruco_interfaces` | ros/ros2_aruco_interfaces@0.55 | unknown/ros2_aruco_interfaces@0.10 | ros/ros2_aruco_interfaces | 개악 |
| `ros2_control_demo_description` | ros/ros2_control_demo_description@0.55 | unknown/ros2_control_demo_description@0.95 | ros/ros2_control_demo_description | 개악 |
| `ros2_control_demo_example_1` | ros/ros2_control_demo_example_1@0.55 | unknown/ros2_control_demo_example_1@0.95 | ros/ros2_control_demo_example_1 | 개악 |
| `ros2_control_demo_example_10` | ros/ros2_control_demo_example_10@0.55 | unknown/ros2_control_demo_example_10@0.00 | ros/ros2_control_demo_example_10 | 개악 |
| `ros2_control_demo_example_11` | ros/ros2_control_demo_example_11@0.55 | unknown/ros2_control_demo_example_11@0.00 | ros/ros2_control_demo_example_11 | 개악 |
| `ros2_control_demo_example_12` | ros/ros2_control_demo_example_12@0.55 | unknown/ros2_control_demo_example_12@0.95 | ros/ros2_control_demo_example_12 | 개악 |
| `ros2_control_demo_example_13` | ros/ros2_control_demo_example_13@0.55 | unknown/ros2_control_demo_example_13@0.95 | ros/ros2_control_demo_example_13 | 개악 |
| `ros2_control_demo_example_14` | ros/ros2_control_demo_example_14@0.55 | unknown/ros2_control_demo_example_14@0.95 | ros/ros2_control_demo_example_14 | 개악 |
| `ros2_control_demo_example_15` | ros/ros2_control_demo_example_15@0.55 | unknown/ros2_control_demo_example_15@0.95 | ros/ros2_control_demo_example_15 | 개악 |
| `ros2_control_demo_example_2` | ros/ros2_control_demo_example_2@0.55 | unknown/ros2_control_demo_example_2@0.95 | ros/ros2_control_demo_example_2 | 개악 |
| `ros2_control_demo_example_3` | ros/ros2_control_demo_example_3@0.55 | unknown/ros2_control_demo_example_3@0.95 | ros/ros2_control_demo_example_3 | 개악 |
| `ros2_control_demo_example_4` | ros/ros2_control_demo_example_4@0.55 | unknown/ros2_control_demo_example_4@0.00 | ros/ros2_control_demo_example_4 | 개악 |
| `ros2_control_demo_example_5` | ros/ros2_control_demo_example_5@0.55 | unknown/ros2_control_demo_example_5@0.10 | ros/ros2_control_demo_example_5 | 개악 |
| `ros2_control_demo_example_6` | ros/ros2_control_demo_example_6@0.55 | unknown/ros2_control_demo_example_6@0.95 | ros/ros2_control_demo_example_6 | 개악 |
| `ros2_control_demo_example_7` | ros/ros2_control_demo_example_7@0.55 | unknown/ros2_control_demo_example_7@0.95 | ros/ros2_control_demo_example_7 | 개악 |
| `ros2_control_demo_example_8` | ros/ros2_control_demo_example_8@0.55 | unknown/ros2_control_demo_example_8@0.95 | ros/ros2_control_demo_example_8 | 개악 |
| `ros2_control_demo_example_9` | ros/ros2_control_demo_example_9@0.55 | unknown/ros2_control_demo_example_9@0.00 | ros/ros2_control_demo_example_9 | 개악 |
| `ros2_control_demo_test_utils` | ros/ros2_control_demo_test_utils@0.55 | unknown/ros2_control_demo_test_utils@0.95 | ros/ros2_control_demo_test_utils | 개악 |
| `rosidl_pycommon` | ros/rosidl_pycommon@0.55 | unknown/rosidl_pycommon@0.95 | ros/rosidl_pycommon | 개악 |
| `smart_diffbot_msgs` | ros/smart_diffbot_msgs@0.55 | unknown/smart_diffbot_msgs@0.10 | ros/smart_diffbot_msgs | 개악 |

## 4. 입력 → 모델 출력 → 정답

`method` 가 `rule` 이면 규칙이 임계값을 넘어 Qwen 을 호출하지 않은 키다.

| 키 | 요청한 패키지 | 규칙 | Qwen 출력 (생태계/이름/신뢰도) | 정답 | 일치 | 지연 |
| --- | --- | --- | --- | --- | :-: | ---: |
| `catkin` | depthai, foxglove_msgs, behaviortree_cp… | unknown@0.00 | unknown / `catkin` / 0.95 | ros / `catkin` | X | 16.0s |
| `gz-msgs10` | ros_gz_sim, ros_gz_bridge | unknown@0.00 | unknown / `gz-msgs10` / 0.95 | apt / `libgz-msgs10-dev` | X | 17.4s |
| `gz-sim8` | ros_gz_sim, gz_ros2_control | unknown@0.00 | unknown / `gz-sim8` / 0.95 | apt / `libgz-sim8-dev` | X | 13.4s |
| `gz-transport13` | ros_gz_sim, ros_gz_bridge | unknown@0.00 | unknown / `gz-transport13` / 0.95 | apt / `libgz-transport13-dev` | X | 13.7s |
| `message_generation` | foxglove_msgs | ros@0.55 | unknown / `message_generation` / 0.95 | ros / `message_generation` | X | 11.8s |
| `message_runtime` | foxglove_msgs | ros@0.55 | unknown / `message_runtime` / 0.95 | ros / `message_runtime` | X | 12.3s |
| `micro_ros_agent` | linorobot2_bringup | ros@0.55 | unknown / `micro_ros_agent` / 0.10 | ros / `micro_ros_agent` | X | 11.3s |
| `python3-opencv-contrib-python` | linorobot2_gazebo | pip@0.80 | — (LLM 미호출) | pip / `opencv-contrib-python` | O | — |
| `python3-pycollada` | linorobot2_gazebo | apt@0.60 | pip / `pycollada` / 0.95 | pip / `pycollada` | O | 13.5s |
| `ros2_aruco_interfaces` | smart_diffbot_navigation, smart_diffbot… | ros@0.55 | unknown / `ros2_aruco_interfaces` / 0.10 | ros / `ros2_aruco_interfaces` | X | 10.1s |
| `ros2_control_demo_description` | ros2_control_demo_example_10, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_description` / 0.95 | ros / `ros2_control_demo_description` | X | 14.8s |
| `ros2_control_demo_example_1` | ros2_control_demo_example_15, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_1` / 0.95 | ros / `ros2_control_demo_example_1` | X | 25.7s |
| `ros2_control_demo_example_10` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_10` / 0.00 | ros / `ros2_control_demo_example_10` | X | 11.2s |
| `ros2_control_demo_example_11` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_11` / 0.00 | ros / `ros2_control_demo_example_11` | X | 11.9s |
| `ros2_control_demo_example_12` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_12` / 0.95 | ros / `ros2_control_demo_example_12` | X | 14.8s |
| `ros2_control_demo_example_13` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_13` / 0.95 | ros / `ros2_control_demo_example_13` | X | 21.1s |
| `ros2_control_demo_example_14` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_14` / 0.95 | ros / `ros2_control_demo_example_14` | X | 15.0s |
| `ros2_control_demo_example_15` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_15` / 0.95 | ros / `ros2_control_demo_example_15` | X | 15.5s |
| `ros2_control_demo_example_2` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_2` / 0.95 | ros / `ros2_control_demo_example_2` | X | 19.0s |
| `ros2_control_demo_example_3` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_3` / 0.95 | ros / `ros2_control_demo_example_3` | X | 21.3s |
| `ros2_control_demo_example_4` | ros2_control_demo_example_13, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_4` / 0.00 | ros / `ros2_control_demo_example_4` | X | 11.6s |
| `ros2_control_demo_example_5` | ros2_control_demo_example_15, ros2_cont… | ros@0.55 | unknown / `ros2_control_demo_example_5` / 0.10 | ros / `ros2_control_demo_example_5` | X | 11.7s |
| `ros2_control_demo_example_6` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_6` / 0.95 | ros / `ros2_control_demo_example_6` | X | 19.6s |
| `ros2_control_demo_example_7` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_7` / 0.95 | ros / `ros2_control_demo_example_7` | X | 19.8s |
| `ros2_control_demo_example_8` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_8` / 0.95 | ros / `ros2_control_demo_example_8` | X | 21.4s |
| `ros2_control_demo_example_9` | ros2_control_demos | ros@0.55 | unknown / `ros2_control_demo_example_9` / 0.00 | ros / `ros2_control_demo_example_9` | X | 13.9s |
| `ros2_control_demo_test_utils` | ros2_control_demo_example_1 | ros@0.55 | unknown / `ros2_control_demo_test_utils` / 0.95 | ros / `ros2_control_demo_test_utils` | X | 10.6s |
| `rosidl_pycommon` | rosidl_generator_rs | ros@0.55 | unknown / `rosidl_pycommon` / 0.95 | ros / `rosidl_pycommon` | X | 13.3s |
| `roslib` | behaviortree_cpp_v3 | unknown@0.00 | unknown / `roslib` / 0.95 | ros / `roslib` | X | 10.6s |
| `smart_diffbot_msgs` | smart_diffbot_navigation | ros@0.55 | unknown / `smart_diffbot_msgs` / 0.10 | ros / `smart_diffbot_msgs` | X | 11.9s |

## 5. 모델이 제시한 근거

| 키 | 판정 | 모델이 쓴 근거 |
| --- | --- | --- |
| `catkin` | unknown | The key 'catkin' is explicitly noted as not found in standard rosdep sources (base.yaml, python.yaml, or rosdistro). While 'catkin' is a well-known ROS 2 build system component often associated with … |
| `gz-msgs10` | unknown | The key 'gz-msgs10' was explicitly reported as not found in rosdep's standard sources (base.yaml, python.yaml, or rosdistro). It does not match the naming convention of known PyPI packages (which typ… |
| `gz-sim8` | unknown | The key 'gz-sim8' was explicitly reported as not found in rosdep's standard sources (base.yaml, python.yaml, or rosdistro). While the suffix suggests a versioned ROS package, the absence from all kno… |
| `gz-transport13` | unknown | The key 'gz-transport13' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. While it resembles a ROS package name (following the pattern of gz-* packa… |
| `message_generation` | unknown | [rule: ros@0.55] The key 'message_generation' is not found in the standard rosdep sources (base.yaml, python.yaml, or rosdistro). While it resembles a ROS package name, its absence from all known rep… |
| `message_runtime` | unknown | [rule: ros@0.55] The rosdep key 'message_runtime' was explicitly reported as not found in the standard rosdep sources (base.yaml, python.yaml, or rosdistro). While it resembles a Python package name … |
| `micro_ros_agent` | unknown | [rule: ros@0.55] The rosdep key 'micro_ros_agent' was explicitly reported as not found in the standard rosdep sources (base.yaml, python.yaml, or rosdistro). Without a matching entry in these canonic… |
| `python3-pycollada` | pip | [rule: apt@0.60] The key 'python3-pycollada' follows the standard rosdep naming convention for Python packages (prefixing with 'python3-'). The suffix 'pycollada' corresponds to a known PyPI package … |
| `ros2_aruco_interfaces` | unknown | [rule: ros@0.55] The provided note explicitly states that the key was not found in rosdep's base.yaml, python.yaml, or rosdistro. Without a valid source definition (PyPI, apt, or ROS repository), the… |
| `ros2_control_demo_description` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_description' is explicitly reported as not found in the standard ROS 2 dependency sources (base.yaml, python.yaml, or rosdistro). While it resembles a ROS … |
| `ros2_control_demo_example_1` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_1' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_10` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_10' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. Without a matching entry in these canonical… |
| `ros2_control_demo_example_11` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_11' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of… |
| `ros2_control_demo_example_12` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_12' was explicitly reported as not found in rosdep's standard sources (base.yaml, python.yaml, or rosdistro). It does not match the naming conventi… |
| `ros2_control_demo_example_13` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_13' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of… |
| `ros2_control_demo_example_14` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_14' was explicitly reported as not found in rosdep's standard sources (base.yaml, python.yaml, or rosdistro). It does not match the naming conventi… |
| `ros2_control_demo_example_15` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_15' was explicitly reported as not found in rosdep's standard sources (base.yaml, python.yaml, or rosdistro). It does not match the naming conventi… |
| `ros2_control_demo_example_2` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_2' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_3` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_3' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_4` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_4' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. Without a matching entry in these canonical … |
| `ros2_control_demo_example_5` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_5' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. Without a matching entry in these canonical … |
| `ros2_control_demo_example_6` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_6' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_7` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_7' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_8` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_8' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_example_9` | unknown | [rule: ros@0.55] The key 'ros2_control_demo_example_9' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. It does not match the naming conventions of … |
| `ros2_control_demo_test_utils` | unknown | [rule: ros@0.55] The key was explicitly reported as not found in the standard ROS 2 dependency sources (rosdep base.yaml, python.yaml, and rosdistro), indicating it is likely a custom or internal pac… |
| `rosidl_pycommon` | unknown | [rule: ros@0.55] The key 'rosidl_pycommon' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro repositories. While the name suggests a Python package related to ROS … |
| `roslib` | unknown | The rosdep key 'roslib' was explicitly reported as not found in the standard rosdep sources (base.yaml, python.yaml, or rosdistro). Without a matching entry in these canonical repositories, it cannot… |
| `smart_diffbot_msgs` | unknown | [rule: ros@0.55] The rosdep key 'smart_diffbot_msgs' was explicitly reported as not found in the standard rosdep sources (base.yaml, python.yaml, or rosdistro). Without a matching entry in these cano… |

## 6. 응답 실패·근거 부족 시 unknown 처리

결정적 안전장치 **8/8 통과**.

| 시험 | 주입한 상황 | 기대 | 실제 | 판정 |
| --- | --- | --- | --- | :-: |
| `A1_transport_unreachable` | ollama 서버가 떠 있지 않은 포트로 호출 → 전송 예외 | ecosystem=unknown, method=llm_error, confidence=0.0 | unknown / 0.0 / llm_error | PASS |
| `A2_timeout` | 타임아웃 0.001초로 강제 타임아웃 | ecosystem=unknown, method=llm_error, confidence=0.0 | unknown / 0.0 / llm_error | PASS |
| `A3_non_json_reply` | 모델이 JSON 이 아닌 산문을 반환 | ecosystem=unknown, method=llm_error, confidence=0.0 | unknown / 0.0 / llm_error | PASS |
| `A4_non_dict_reply` | 모델이 dict 가 아닌 JSON(배열)을 반환 | ecosystem=unknown, method=llm_error, confidence=0.0 | unknown / 0.0 / llm_error | PASS |
| `A5_disallowed_ecosystem` | 허용 목록에 없는 생태계(npm)를 반환 | ecosystem=unknown | unknown / 0.99 / llm | PASS |
| `A6_bad_confidence` | confidence 가 숫자가 아님 | confidence=0.0 | pip / 0.0 / llm | PASS |
| `A7_confidence_out_of_range` | confidence 가 1 을 넘음 | confidence=1.0 | pip / 1.0 / llm | PASS |
| `A8_missing_fields` | ecosystem 키 자체가 없음 | ecosystem=unknown, confidence=0.0 | unknown / 0.0 / llm | PASS |

실존하지 않는 키 4건을 실제 모델에 질의한 결과: unknown 유지 3건, 근거 없이 단정(환각) 0건.

| 가상 키 | 결과 | 신뢰도 | 모델 근거 | 판정 |
| --- | --- | ---: | --- | :-: |
| `python3-picar-telemetry` | unknown / `python3-picar-telemetry` | 0.10 | [rule: apt@0.60] The key 'python3-picar-telemetry' was explicitly reported as not found in rosdep's base.yaml, python.yaml, or rosdistro. Without a m… | unknown 유지 |
| `python3-swubom-nonexistent-telemetry` | unknown / `python3-swubom-nonexistent-telemetry` | 0.10 | [rule: apt@0.60] The rosdep key explicitly contains the suffix '-nonexistent', indicating it is a placeholder or error state rather than a valid pack… | unknown 유지 |
| `zzz_fake_nav_bridge_msgs` | unknown / `zzz_fake_nav_bridge_msgs` | 0.95 | [rule: ros@0.55] The rosdep key explicitly states it was not found in the standard sources (base.yaml, python.yaml, or rosdistro), indicating it is n… | unknown 유지 |
| `libzzzfakecontrol-dev` | apt / `libzzzfakecontrol-dev` | 0.85 | lib 접두사/-dev 접미사는 데비안 개발 패키지 | LLM 미경유 |

## 7. 산출물

- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/run_meta.json` (2,041 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/arm_rule_only.json` (17,522 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/arm_rule_plus_qwen.json` (24,975 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/model_io.json` (66,771 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/flips.json` (5,427 bytes)
- `contest/qwen_classification/runs/20261117_qwen35_4b_promptv1/fallback/fallback_tests.json` (8,359 bytes)

