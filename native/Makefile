CC ?= cc
CFLAGS ?= -O2 -std=c17 -Wall -Wextra -Werror
BUILD := build
SOURCES := rel_vm.c harness.c rel_vm.S

.PHONY: all check sanitize clean
all: $(BUILD)/rel-harness

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/rel-harness: $(SOURCES) rel_vm.h rel_vm_offsets.h | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $(SOURCES)

check: all
	./$(BUILD)/rel-harness --self-test --campaign 20000 --summary $(BUILD)/campaign.json --trace $(BUILD)/trace.json

sanitize: | $(BUILD)
	$(CC) -O1 -g -std=c17 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer -o $(BUILD)/rel-harness-sanitize $(SOURCES)
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 ./$(BUILD)/rel-harness-sanitize --self-test --campaign 20000 --summary $(BUILD)/campaign-sanitized.json --trace $(BUILD)/trace-sanitized.json

clean:
	rm -rf $(BUILD)
