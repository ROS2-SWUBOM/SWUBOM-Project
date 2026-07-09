// fixture: cpp_publisher_cmdvel
// 목적: 토픽 이름이 "문자열 리터럴"인 가장 쉬운 경우 (Tier 2 추출 대상).
//   → 메시지 타입(geometry_msgs::msg::Twist)과 토픽("cmd_vel") 모두 추출 가능해야 함.
#include <rclcpp/rclcpp.hpp>
#include <geometry_msgs/msg/twist.hpp>

class CmdVelPublisher : public rclcpp::Node
{
public:
  CmdVelPublisher()
  : rclcpp::Node("cmd_vel_publisher")
  {
    // 토픽 이름이 그 자리에 리터럴로 존재 → Tier 2 로 이름까지 확보
    cmd_vel_pub_ = this->create_publisher<geometry_msgs::msg::Twist>(
      "cmd_vel", rclcpp::QoS(10));
  }

private:
  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr cmd_vel_pub_;
};
