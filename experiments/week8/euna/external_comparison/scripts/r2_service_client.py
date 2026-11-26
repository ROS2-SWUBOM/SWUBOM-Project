import rclpy
from rclpy.node import Node
from example_interfaces.srv import AddTwoInts


def main():
    rclpy.init()

    node = Node("external_service_client")

    client = node.create_client(
        AddTwoInts,
        "add_two_ints"
    )

    try:
        if not client.wait_for_service(timeout_sec=15.0):
            raise RuntimeError("Service unavailable")

        request = AddTwoInts.Request()
        request.a = 2
        request.b = 3

        future = client.call_async(request)

        rclpy.spin_until_future_complete(
            node, future, timeout_sec=10.0
        )

        if not future.done():
            raise RuntimeError("Service response timeout")

        response = future.result()

        assert response.sum == 5

        node.get_logger().info(
            f"SERVICE_RESULT={response.sum}"
        )

        node.get_logger().info(
            "Keeping client alive for graph capture"
        )

        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
