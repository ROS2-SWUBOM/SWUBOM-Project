// fixture: cpp_publisher_param
// 목적: 실제 Nav2 의 전형 — 토픽 이름이 "파라미터 변수"인 경우 (Tier 1 만 가능, Tier 3 대상).
//   → 메시지 타입(geometry_msgs::msg::Twist)은 추출되지만,
//     토픽 이름 "cmd_vel" 은 create_publisher 자리엔 없고 declare_parameter 기본값에 분리돼 있음.
//   → Tier 1(정규식)로는 타입만, 실제 토픽명은 Tier 3(파라미터 해소)에서만 확보 가능.
#include <rclcpp/rclcpp.hpp>
#include <geometry_msgs/msg/twist.hpp>
#include <nav2_util/lifecycle_node.hpp>

class VelocitySmoother : public nav2_util::LifecycleNode
{
public:
  VelocitySmoother()
  : nav2_util::LifecycleNode("velocity_smoother")
  {
    // 실제 토픽명은 여기 분리돼 있다 (Tier 3 가 상관분석으로 풀어야 함)
    declare_parameter("cmd_vel_out_topic", rclcpp::ParameterValue("cmd_vel"));
    std::string cmd_vel_out_topic = get_parameter("cmd_vel_out_topic").as_string();

    // create_publisher 자리엔 변수만 있음 → Tier 1 은 타입만 잡는다
    smoothed_cmd_pub_ = this->create_publisher<geometry_msgs::msg::Twist>(
      cmd_vel_out_topic, rclcpp::QoS(1));
  }

private:
  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr smoothed_cmd_pub_;
};
