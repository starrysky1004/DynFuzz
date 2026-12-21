cmake_minimum_required(VERSION 3.16)
project(distance_calculator)

if (NOT CMAKE_BUILD_TYPE)
    message(STATUS "Setting build type to 'Release' as none was specified.")
    set(CMAKE_BUILD_TYPE "Release" CACHE
        STRING "Choose the type of build." FORCE)
endif()


find_package(Boost CONFIG
    REQUIRED
    COMPONENTS program_options graph regex
    )

set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(distance.bin distance.bin.cc)
target_compile_options(distance.bin PRIVATE -Wall -Wextra)
target_link_libraries(distance.bin ${Boost_LIBRARIES})
