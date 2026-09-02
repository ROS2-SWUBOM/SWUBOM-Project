from setuptools import setup

package_name = 'nav2_amc1'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='demo',
    maintainer_email='demo@example.com',
    description='DEMO ONLY. 시연용 재현 패키지.',
    license='MIT',
    entry_points={
        'console_scripts': [
            'localizer = nav2_amc1.localizer:main',
        ],
    },
)
