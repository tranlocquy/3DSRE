cmake_minimum_required(VERSION 3.15)
project(Replicad)
set(CMAKE_CXX_STANDARD 17)
include_directories(include)
add_compile_options(-fexceptions -frtti -w)
add_compile_definitions(IGNORE_NO_ATOMICS=1 OCCT_NO_PLUGINS)
if(MULTI)
    set(module replicad_multi)
    add_compile_options(-pthread)
    add_link_options(-pthread "-sPTHREAD_POOL_SIZE=Module['pthreadPoolSize']||2")
else()
    set(module replicad_single)
endif()

add_library(occt STATIC
@OCCT@
)
target_precompile_headers(occt PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_CURRENT_SOURCE_DIR}/pch.hxx>")
set_source_files_properties(../replicad-occt/src/BinTools/BinTools_ShapeReader.cxx
                            PROPERTIES SKIP_PRECOMPILE_HEADERS ON)
add_executable(${module}
@BINDINGS@
)
target_precompile_headers(${module} PRIVATE bind-pch.hxx)
target_link_libraries(${module} PRIVATE occt)
target_link_options(${module} PRIVATE --bind -fexceptions -sDISABLE_EXCEPTION_CATCHING=1
                    -sEXPORT_ES6 -sUSE_ES6_IMPORT_META=0 -sENVIRONMENT=web,worker
                    -sALLOW_MEMORY_GROWTH -sEXPORTED_RUNTIME_METHODS=FS -sSTACK_SIZE=5242880
                    -sMODULARIZE -sEXPORT_NAME=Module)
