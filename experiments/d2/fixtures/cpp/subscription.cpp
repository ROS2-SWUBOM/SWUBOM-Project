// fixture: cpp_subscription
// 목적: subscription 추출 + 멀티라인 호출(인자 개행) 처리 확인.
//   → create_subscription 이 여러 줄에 걸쳐 있어도 타입/토픽을 잡아야 함.
//   주석 안의 create_publisher 는 "오탐"이므로 절대 잡히면 안 됨(음성 함정).
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/laser_scan.hpp>

class ScanListener : public rclcpp::Node
{
public:
  ScanListener()
  : rclcpp::Node("scan_listener")
  {
    // NOTE: 예전엔 create_publisher<Foo>("bar") 를 여기 뒀었다 (주석 → 잡히면 안 됨)
    scan_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
      "scan",
      rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::LaserScan::SharedPtr) {});
  }

private:
  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_sub_;
};
