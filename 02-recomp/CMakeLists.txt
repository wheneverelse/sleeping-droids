# harbour - ReXGlue Recompiled Project
#
# SDK boilerplate lives in generated/rexglue.cmake.

cmake_minimum_required(VERSION 3.25)
project(harbour LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(generated/rexglue.cmake)

# Sources
set(HARBOUR_SOURCES
    src/main.cpp
)

if(WIN32)
    add_executable(harbour WIN32 ${HARBOUR_SOURCES})
else()
    add_executable(harbour ${HARBOUR_SOURCES})
endif()

rexglue_setup_target(harbour)
