cmake_minimum_required(VERSION 3.16)
project(manifold LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Compiler optimization and warnings
if(CMAKE_C_COMPILER_ID MATCHES "Clang|AppleClang|GNU")
    add_compile_options(-Wall -Wextra -Wpedantic -O3 -fPIC)
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter)

include_directories(
    include
    runtime
    c_fastpath
    src
)

# The protocol stack is written in eC and lowered to C by tools/ectrans.py,
# exactly like the Makefile does. ectrans resolves paths relative to the
# repository root, so it always runs from there.
set(ECTRANS ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/ectrans.py)
set(GEN_DIR ${CMAKE_BINARY_DIR}/generated)
file(MAKE_DIRECTORY ${GEN_DIR})
file(GLOB_RECURSE EC_SRCS CONFIGURE_DEPENDS
    "${CMAKE_SOURCE_DIR}/src/*.ec"
    "${CMAKE_SOURCE_DIR}/tests/*.ec"
    "${CMAKE_SOURCE_DIR}/include/*.eh"
)

function(ectrans_generate output)
    add_custom_command(
        OUTPUT ${GEN_DIR}/${output}
        COMMAND ${ECTRANS} ${ARGN} -o ${GEN_DIR}/${output}
        WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
        DEPENDS ${EC_SRCS} ${CMAKE_SOURCE_DIR}/tools/ectrans.py
        COMMENT "ectrans ${output}"
        VERBATIM
    )
endfunction()

ectrans_generate(manifold_core.c --bundle-src)
ectrans_generate(main.c -i src/main.ec)
ectrans_generate(DiagTerminal.c -i src/app/DiagTerminal.ec)
ectrans_generate(test_runner.c --bundle-tests)
ectrans_generate(bench_runner.c -i tests/bench_runner.ec)

file(GLOB_RECURSE C_FASTPATH_SRCS CONFIGURE_DEPENDS "c_fastpath/*.c")
file(GLOB_RECURSE RUNTIME_SRCS CONFIGURE_DEPENDS "runtime/*.c")

add_library(manifold_core STATIC
    ${GEN_DIR}/manifold_core.c
    ${C_FASTPATH_SRCS}
    ${RUNTIME_SRCS}
)

# llround and friends live in libm on glibc.
find_library(MATH_LIBRARY m)
if(MATH_LIBRARY)
    target_link_libraries(manifold_core PUBLIC ${MATH_LIBRARY})
endif()

function(manifold_executable target output_name generated)
    add_executable(${target} ${GEN_DIR}/${generated})
    target_link_libraries(${target} PRIVATE manifold_core)
    set_target_properties(${target} PROPERTIES
        OUTPUT_NAME ${output_name}
        RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
endfunction()

manifold_executable(manifold_app manifold main.c)
manifold_executable(manifold_terminal manifold_terminal DiagTerminal.c)
manifold_executable(manifold_test manifold_test test_runner.c)
manifold_executable(manifold_bench manifold_bench bench_runner.c)

# Enable CTest
enable_testing()
add_test(NAME ManifoldAllTests COMMAND manifold_test)
