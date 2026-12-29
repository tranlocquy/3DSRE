LOCAL = ../.local/quadriflow
WASI_SDK_PATH ?= $(LOCAL)/wasi-sdk-24.0-arm64-macos
CXX = "$(WASI_SDK_PATH)/bin/clang++"
COMMON = -std=c++17 -O3 -DNDEBUG -fno-exceptions -I. -I$(LOCAL)/src -isystem $(LOCAL)/eigen-git-mirror-3.3.7 -I$(LOCAL)/QuadriFlow/3rd/pcg32
LINK = -mexec-model=reactor -Wl,-z,stack-size=8388608 -Wl,--strip-all
MT = --target=wasm32-wasi-threads -pthread -DQF_THREADS
SOURCES = $(notdir $(wildcard $(LOCAL)/src/*.cpp)) wrapper.cpp
ST_OBJECTS = $(addprefix $(LOCAL)/st/,$(SOURCES:.cpp=.o))
MT_OBJECTS = $(addprefix $(LOCAL)/mt/,$(SOURCES:.cpp=.o))
vpath %.cpp $(LOCAL)/src

.PHONY: all
all: $(LOCAL)/qf.wasm $(LOCAL)/qf_mt.wasm

$(LOCAL)/qf.wasm: $(ST_OBJECTS)
	$(CXX) $(LINK) $^ -o $@.tmp
	mv $@.tmp $@

$(LOCAL)/qf_mt.wasm: $(MT_OBJECTS)
	$(CXX) $(LINK) $(MT) -Wl,--import-memory,--export-memory,--max-memory=4294967296 $^ -o $@.tmp
	mv $@.tmp $@

$(LOCAL)/st/%.o: %.cpp Makefile
	@mkdir -p $(@D)
	$(CXX) $(COMMON) -MMD -MP -c $< -o $@

$(LOCAL)/mt/%.o: %.cpp Makefile
	@mkdir -p $(@D)
	$(CXX) $(COMMON) $(MT) -MMD -MP -c $< -o $@

-include $(ST_OBJECTS:.o=.d) $(MT_OBJECTS:.o=.d)
