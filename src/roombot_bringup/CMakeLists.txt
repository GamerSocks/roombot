cmake_minimum_required(VERSION 3.20)
project(roombot_bringup)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch urdf
  DESTINATION share/${PROJECT_NAME}
)

install(PROGRAMS scripts/roombot
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
