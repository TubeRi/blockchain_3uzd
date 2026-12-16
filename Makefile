CXXFLAGS ?= -std=c++11 -O2 -Wall -Wextra
PKG_CONFIG ?= pkg-config
LIBBITCOIN = libbitcoin-system
EXEEXT ?=
MERKLE = run_merkle$(EXEEXT)

.PHONY: all test check-libbitcoin
all: $(MERKLE)

check-libbitcoin:
	@$(PKG_CONFIG) --print-errors --exists $(LIBBITCOIN) || (echo Install Libbitcoin v3.8.0 and set PKG_CONFIG_PATH. See README.md. && exit 1)

$(MERKLE): merkle/main.cpp | check-libbitcoin
	$(CXX) $(CXXFLAGS) $(shell $(PKG_CONFIG) --cflags $(LIBBITCOIN)) $< $(shell $(PKG_CONFIG) --static --libs $(LIBBITCOIN)) -o $@

test: $(MERKLE)
	./$(MERKLE) --test
