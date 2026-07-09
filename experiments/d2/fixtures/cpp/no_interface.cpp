// fixture: cpp_no_interface
// 목적: 음성 대조군 — pub/sub/service/action 을 전혀 만들지 않는 노드.
//   → 추출 결과가 반드시 0 이어야 함 (오탐 검증).
//   문자열 "cmd_vel" 이 코드에 등장하지만 create_* 호출이 아니므로 인터페이스가 아니다.
#include <rclcpp/rclcpp.hpp>
#include <string>

class ParamOnlyNode : public rclcpp::Node
{
public:
  ParamOnlyNode()
  : rclcpp::Node("param_only_node")
  {
    // 인터페이스 생성 없음. 문자열 리터럴만 존재 (함정).
    std::string label = "cmd_vel";
    (void)label;
    int timeout_ms = 100;
    (void)timeout_ms;
  }
};
