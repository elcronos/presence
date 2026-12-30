OUT ?= ../../build/gs/bin
CXXFLAGS = -std=c++20 -O3 -march=native -ffast-math -mprefer-vector-width=512 -fopenmp-simd -Wall -Wno-misleading-indentation -pthread
all: $(OUT)/splat $(OUT)/gradcheck
$(OUT)/%: %.cpp core.hpp
	mkdir -p $(OUT) && $(CXX) $(CXXFLAGS) $< -o $@
