import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from action_msgs.msg import GoalStatus
from example_interfaces.action import Fibonacci


def main():
    rclpy.init()

    node = Node("external_action_client")

    client = ActionClient(
        node, Fibonacci, "fibonacci"
    )

    def feedback_callback(message):
        node.get_logger().info(
            f"FEEDBACK={list(message.feedback.sequence)}"
        )

    try:
        if not client.wait_for_server(timeout_sec=15.0):
            raise RuntimeError("Action server unavailable")

        goal = Fibonacci.Goal()
        goal.order = 5

        future = client.send_goal_async(
            goal,
            feedback_callback=feedback_callback,
        )

        rclpy.spin_until_future_complete(
            node, future, timeout_sec=10.0
        )

        if not future.done():
            raise RuntimeError("Goal response timeout")

        handle = future.result()

        if not handle.accepted:
            raise RuntimeError("Goal rejected")

        node.get_logger().info("GOAL_ACCEPTED")

        result_future = handle.get_result_async()

        rclpy.spin_until_future_complete(
            node, result_future, timeout_sec=20.0
        )

        if not result_future.done():
            raise RuntimeError("Action result timeout")

        response = result_future.result()

        assert response.status == GoalStatus.STATUS_SUCCEEDED

        sequence = list(response.result.sequence)

        assert sequence == [0, 1, 1, 2, 3, 5]

        node.get_logger().info(
            f"ACTION_RESULT={sequence}"
        )

        node.get_logger().info(
            "ACTION_SUCCEEDED"
        )

        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        client.destroy()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
