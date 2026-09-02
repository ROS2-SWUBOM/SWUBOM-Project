from setuptools import setup

package_name = 'picar_b_bridge'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/bridge.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='swubom',
    maintainer_email='swubom@example.com',
    description='ROS 2 bridge from /cmd_vel to the PiCar-B gateway over TCP.',
    license='MIT',
    entry_points={
        'console_scripts': [
            'bridge = picar_b_bridge.bridge:main',
        ],
    },
)
