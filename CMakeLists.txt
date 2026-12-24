cmake_minimum_required(VERSION 3.20)

project(DRAGON_Disaster_Response_and_Public_Safety_Coordination_Network
    VERSION 1.0.0
    DESCRIPTION "Local-first disaster response coordination workspace"
    LANGUAGES CXX
)

add_executable(dragon-cli main.cpp)
target_compile_features(dragon-cli PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(dragon-cli PRIVATE /W4 /permissive-)
else()
    target_compile_options(dragon-cli PRIVATE -Wall -Wextra -Wpedantic)
endif()

enable_testing()
add_test(NAME dragon-cli-smoke COMMAND dragon-cli --check)
