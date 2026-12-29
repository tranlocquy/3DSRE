.PHONY: setup recover build run smoke index
ELECTRON = .local/runtime/Electron.app/Contents/MacOS/Electron
setup:
	bash bootstrap.sh
recover: setup
	python3 recover.py recover
index:
	python3 index_source.py
build: index
	python3 recover.py build
run: build
	mkdir -p .local/home
	HOME="$(CURDIR)/.local/home" "$(ELECTRON)" "$(CURDIR)/launch.cjs"
smoke: build
	mkdir -p .local/home
	HOME="$(CURDIR)/.local/home" "$(ELECTRON)" "$(CURDIR)/smoke.cjs"

.PHONY: engine-setup native kernel-test compare wasm engine-build engine-smoke engine-run source-build source-smoke source-run
engine-setup:
	bash engine-setup.sh
.local/occt-build/.compiled: native/occt.sh native/pch.cmake
	bash engine-setup.sh --native
	bash native/occt.sh
	touch $@
.local/native/3dsre-kern: .local/occt-build/.compiled native/kernel.cpp native/fixtures.cpp native/build.sh
	bash native/build.sh
native: .local/native/3dsre-kern
kernel-test: native
	python3 native/test_kernel.py
compare: native
	python3 native/test_kernel.py --compare
wasm: engine-setup
	python3 wasm/roundtrip.py
.local/wasm/inventory.json: wasm/roundtrip.py wasm/encoding.py $(wildcard .local/wasm/*.wat)
	bash engine-setup.sh
	python3 wasm/roundtrip.py
.PHONY: cpp-wasm source-ready occt
occt:
	bash engine-setup.sh --native
	bash native/occt.sh
	touch .local/occt-build/.compiled
cpp-wasm:
	bash wasm-source/build.sh
source-ready:
	bash wasm-source/build.sh --missing
source-build: index native source-ready
engine-build: index native .local/wasm/inventory.json
engine-build source-build:
	python3 engine.py $(if $(filter engine-build,$@),rebuilt,source)
	python3 check-engine.py $(if $(filter engine-build,$@),rebuilt,source)
engine-smoke engine-run: engine-build
	mkdir -p .local/home
	PCC_ENGINE=rebuilt HOME="$(CURDIR)/.local/home" "$(ELECTRON)" "$(CURDIR)/$(if $(filter engine-run,$@),launch,smoke).cjs"
source-smoke source-run: source-build
	mkdir -p .local/home
	PCC_ENGINE=source HOME="$(CURDIR)/.local/home" "$(ELECTRON)" "$(CURDIR)/$(if $(filter source-run,$@),launch,smoke).cjs"

.PHONY: source-kit
source-kit:
	bash source-kit.sh
