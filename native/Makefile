# Builds libretro-gambatte (static, with gambatte-dual.patch applied) + glue for a target.
#   make TARGET=android android  -> out/android/libshantaedual.so
#   make TARGET=host host        -> out/host/drive (desktop test driver)
CORE_DIR := $(GAMBATTE)/libgambatte/src
include $(GAMBATTE)/Makefile.common
TARGET ?= android
ROOT := $(abspath ..)
# make can't use paths with spaces (this folder has had them since the Nov 2026 move), so use the relative path then
ifneq ($(words $(ROOT)),1)
ROOT := ..
endif
OBJDIR := $(ROOT)/out/$(TARGET)/obj
LIBCXX := $(HOME)/src/libcxx
ifeq ($(TARGET),android)
CC := clang --target=aarch64-linux-android23 --sysroot=$(ROOT)/out/sysroot
CXX := clang++ --target=aarch64-linux-android23 --sysroot=$(ROOT)/out/sysroot -nostdinc++ \
  -isystem $(ROOT)/out/libcxx/include -isystem $(LIBCXX)/libcxx/include -isystem $(LIBCXX)/libcxxabi/include
# -fno-omit-frame-pointer (0.65, Dual Playbook 15): crashlog.c follows frame pointers for a crash report's call chain.
# Every object must have it: after changing CFLAGS delete out/android/obj and libgambatte.a (the rules only see sources).
CFLAGS := -O2 -fPIC -ffunction-sections -fdata-sections -fvisibility=hidden -fno-omit-frame-pointer -DANDROID
CXXONLY := -fno-exceptions -fno-rtti -D_LIBCPP_DISABLE_EXTERN_TEMPLATE -D_LIBCPP_HAS_NO_VENDOR_AVAILABILITY_ANNOTATIONS
else
CC := clang
CXX := clang++
CFLAGS := -O1 -g -fPIC -DGBX_TRACE
CXXONLY := -fno-exceptions -fno-rtti
endif
DEFS := -D__LIBRETRO__ -DHAVE_STDINT_H -DHAVE_INTTYPES_H -DCC_RESAMPLER_NO_HIGHPASS -DVIDEO_RGB565 -DNDEBUG
CFLAGS += $(INCFLAGS) $(DEFS) -Wno-everything
CORE_CXX := $(filter-out %/libretro/libretro.cpp,$(SOURCES_CXX))
OBJS := $(patsubst $(GAMBATTE)/%.cpp,$(OBJDIR)/%.o,$(CORE_CXX)) $(patsubst $(GAMBATTE)/%.c,$(OBJDIR)/%.o,$(SOURCES_C)) $(OBJDIR)/gbglue.o
$(OBJDIR)/%.o: $(GAMBATTE)/%.cpp
	@mkdir -p $(dir $@)
	@$(CXX) $(CFLAGS) $(CXXONLY) -std=gnu++11 -c $< -o $@
$(OBJDIR)/%.o: $(GAMBATTE)/%.c
	@mkdir -p $(dir $@)
	@$(CC) $(CFLAGS) -std=gnu99 -c $< -o $@
$(OBJDIR)/gbglue.o: gbglue.cpp $(GAMBATTE)/libgambatte/libretro/libretro.cpp
	@mkdir -p $(dir $@)
	@$(CXX) $(CFLAGS) $(CXXONLY) -std=gnu++11 -c $< -o $@
$(ROOT)/out/$(TARGET)/libgambatte.a: $(OBJS)
	@llvm-ar rcs $@ $^
# RetroAchievements, softcore (0.61, Dual Playbook 13): rcheevos 12.3.0 (native/rcheevos, MIT; Secret of Mana Dual's
# copy, the same as Portrait of Ruin Dual's), the parts rc_client needs. Hashing only for cartridges (ra.c hashes the
# ROM file): no disc, zip or encrypted formats. A release build of it (-DNDEBUG, in DEFS too: no assert() strings).
# Its sources are named relative (make runs in native/), so no build path reaches the library's strings. SD_RA turns
# on gbjni.c's calls; the recomp alpha (native/recomp) builds gbjni.c without it. The glue (ra.c, ra.h, rajni.c) is the
# app's own code since 0.63 (ra.h says why).
RC := rcheevos
RC_SRCS := $(shell cd $(RC)/src && find . -name '*.c' | sed 's|^\./||' | sort)
RC_DEFS := -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG
RC_OBJS := $(addprefix $(OBJDIR)/rc/,$(subst /,_,$(RC_SRCS:.c=.o)))
define rc_rule
$(OBJDIR)/rc/$(subst /,_,$(1:.c=.o)): $(RC)/src/$(1)
	@mkdir -p $$(dir $$@)
	@$$(CC) $$(CFLAGS) -std=gnu99 $$(RC_DEFS) -I$$(RC)/include -I$$(RC)/src -c -o $$@ $$<
endef
$(foreach s,$(RC_SRCS),$(eval $(call rc_rule,$(s))))
RA_OBJS := $(OBJDIR)/ra.o $(OBJDIR)/rajni.o
$(OBJDIR)/ra.o: ra.c ra.h gbcore.h
	@mkdir -p $(OBJDIR)
	$(CC) $(CFLAGS) -std=gnu99 $(RC_DEFS) -I$(RC)/include -c ra.c -o $@
$(OBJDIR)/rajni.o: rajni.c ra.h
	@mkdir -p $(OBJDIR)
	$(CC) $(CFLAGS) -std=gnu99 -c rajni.c -o $@
# SD_REWIND (0.65, rewind.c) and SD_CRASH (0.65, crashlog.c) turn on gbjni.c's REWIND and crash-report calls, as SD_RA
# does RetroAchievements'; the recomp alpha builds gbjni.c without them. SD_GFX (0.68, gfxmap.inc) is the HD-2D effects' map:
# benched in 0.70, so it's off the android line (put it back there with MainActivity.HD2D); the driver keeps it for tests/gfx.
android:$(ROOT)/out/android/libgambatte.a $(RA_OBJS) $(RC_OBJS) gbjni.c gbcore.c wide.c gfxmap.inc extract.c rewind.c crashlog.c crashlog.h cxxrt.c ra.h jni.map
	$(CC) $(CFLAGS) -DSD_RA -DSD_REWIND -DSD_CRASH -std=gnu99 -shared -nostdlib -fuse-ld=lld -Wl,--gc-sections -Wl,-soname,libshantaedual.so \
	  -Wl,--version-script=jni.map -Wl,-z,max-page-size=16384 \
	  gbjni.c gbcore.c wide.c extract.c rewind.c crashlog.c cxxrt.c $(RA_OBJS) $(RC_OBJS) $(ROOT)/out/android/libgambatte.a -L$(ROOT)/out/sysroot/usr/lib -lbuiltins -lm -llog -ldl -lc \
	  -o $(ROOT)/out/android/libshantaedual.so
host: $(ROOT)/out/host/libgambatte.a drive.c gbcore.c wide.c gfxmap.inc extract.c rewind.c
	$(CXX) $(CFLAGS) -DSD_REWIND -DSD_GFX -DSD_GFX_CHECK -x c drive.c gbcore.c wide.c extract.c rewind.c -x none $(ROOT)/out/host/libgambatte.a -lm -o $(ROOT)/out/host/drive
