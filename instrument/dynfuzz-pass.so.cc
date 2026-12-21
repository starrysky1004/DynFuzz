/*
   dynfuzz - LLVM instrumentation pass
   ---------------------------------

   Copyright 2015, 2016 Google Inc. All rights reserved.

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at:

     http://www.apache.org/licenses/LICENSE-2.0

 */

#define AFL_LLVM_PASS

#include "../afl-2.57b/config.h"
#include "../afl-2.57b/debug.h"

#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#include <iostream>
#include <fstream>
#include <string>
#include <sstream>
#include <list>
#include <algorithm>
#include <vector>
#include <map>
#include <climits>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/file.h>
#include <fcntl.h>

#include "llvm/ADT/Statistic.h"
#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/LegacyPassManager.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/Debug.h"
#include "llvm/Transforms/IPO/PassManagerBuilder.h"
#include "llvm/Support/CommandLine.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/raw_ostream.h"
#include "llvm/Analysis/CFGPrinter.h"

#if defined(LLVM34)
#include "llvm/DebugInfo.h"
#else
#include "llvm/IR/DebugInfo.h"
#endif

#if defined(LLVM34) || defined(LLVM35) || defined(LLVM36)
#define LLVM_OLD_DEBUG_API
#endif

using namespace llvm;

struct bb_dist_info {
  int distance;
  int target_idx;
  int target_dist;
};

class MetadataLock {
  int fd;
public:
  explicit MetadataLock(const std::string &directory) {
    std::string path = directory + "/.dynfuzz-metadata.lock";
    fd = open(path.c_str(), O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (fd < 0 || flock(fd, LOCK_EX) < 0)
      FATAL("Cannot lock preprocessing metadata in %s", directory.c_str());
  }
  ~MetadataLock() { flock(fd, LOCK_UN); close(fd); }
  MetadataLock(const MetadataLock &) = delete;
  MetadataLock &operator=(const MetadataLock &) = delete;
};

static std::map<std::string, int> read_targets(const std::string &filename) {
  std::ifstream input(filename);
  if (!input) FATAL("Cannot open target file %s", filename.c_str());
  std::map<std::string, int> result;
  std::string line;
  unsigned row = 0;
  while (std::getline(input, line)) {
    ++row;
    line = line.substr(0, line.find('#'));
    std::istringstream stream(line);
    std::string target, weight_text, extra;
    if (!(stream >> target)) continue;
    int weight = 100;
    if (stream >> weight_text) {
      size_t consumed = 0;
      long long parsed = 0;
      try { parsed = std::stoll(weight_text, &consumed); }
      catch (const std::exception &) { FATAL("Invalid target weight on line %u", row); }
      if (consumed != weight_text.size() || parsed <= 0 || parsed > INT_MAX || (stream >> extra))
        FATAL("Invalid target weight on line %u", row);
      weight = static_cast<int>(parsed);
    }
    size_t slash = target.find_last_of("/\\");
    if (slash != std::string::npos) target = target.substr(slash + 1);
    size_t colon = target.find_last_of(':');
    if (colon == std::string::npos || colon == 0 || colon + 1 == target.size())
      FATAL("Expected file:line target on line %u", row);
    std::string location = target.substr(colon + 1);
    size_t consumed = 0;
    unsigned long source_line = 0;
    try { source_line = std::stoul(location, &consumed); }
    catch (const std::exception &) { FATAL("Invalid source line on line %u", row); }
    if (!source_line || source_line > INT_MAX || consumed != location.size() ||
        std::to_string(source_line) != location)
      FATAL("Invalid source line on line %u", row);
    if (!result.emplace(target, weight).second) FATAL("Duplicate target %s", target.c_str());
    if (result.size() > MAX_TARGETS) FATAL("Too many targets (maximum %u)", MAX_TARGETS);
  }
  if (!input.eof()) FATAL("Failed reading target file %s", filename.c_str());
  if (result.empty()) FATAL("Target file %s has no entries", filename.c_str());
  return result;
}

static void split_csv_line(const std::string &line,
                           std::vector<std::string> &parts) {
  parts.clear();
  size_t start = 0;
  while (start <= line.size()) {
    size_t pos = line.find(',', start);
    if (pos == std::string::npos) {
      parts.push_back(line.substr(start));
      break;
    }
    parts.push_back(line.substr(start, pos - start));
    start = pos + 1;
  }
}

cl::opt<std::string> DistanceFile(
    "distance",
    cl::desc("Distance file containing the distance of each basic block to the provided targets."),
    cl::value_desc("filename")
);

cl::opt<std::string> TargetsFile(
    "targets",
    cl::desc("Input file containing the target lines of code."),
    cl::value_desc("targets"));

cl::opt<std::string> OutDirectory(
    "outdir",
    cl::desc("Output directory where Ftargets.txt, Fnames.txt, and BBnames.txt are generated."),
    cl::value_desc("outdir"));

namespace llvm {

template<>
struct DOTGraphTraits<Function*> : public DefaultDOTGraphTraits {
  DOTGraphTraits(bool isSimple=true) : DefaultDOTGraphTraits(isSimple) {}

  static std::string getGraphName(Function *F) {
    return "CFG for '" + F->getName().str() + "' function";
  }

  std::string getNodeLabel(BasicBlock *Node, Function *Graph) {
    if (!Node->getName().empty()) {
      return Node->getName().str();
    }

    std::string Str;
    raw_string_ostream OS(Str);

    Node->printAsOperand(OS, false);
    return OS.str();
  }
};

} // namespace llvm

namespace {

  class AFLCoverage : public ModulePass {

    public:

      static char ID;
      AFLCoverage() : ModulePass(ID) { }

      bool runOnModule(Module &M) override;

      // StringRef getPassName() const override {
      //  return "American Fuzzy Lop Instrumentation";
      // }

  };

}

char AFLCoverage::ID = 0;

static void getDebugLoc(const Instruction *I, std::string &Filename,
                        unsigned &Line) {
#ifdef LLVM_OLD_DEBUG_API
  DebugLoc Loc = I->getDebugLoc();
  if (!Loc.isUnknown()) {
    DILocation cDILoc(Loc.getAsMDNode(M.getContext()));
    DILocation oDILoc = cDILoc.getOrigLocation();

    Line = oDILoc.getLineNumber();
    Filename = oDILoc.getFilename().str();

    if (Filename.empty()) {
      Line = cDILoc.getLineNumber();
      Filename = cDILoc.getFilename().str();
    }
  }
#else
  if (DILocation *Loc = I->getDebugLoc()) {
    Line = Loc->getLine();
    Filename = Loc->getFilename().str();

    if (Filename.empty()) {
      DILocation *oDILoc = Loc->getInlinedAt();
      if (oDILoc) {
        Line = oDILoc->getLine();
        Filename = oDILoc->getFilename().str();
      }
    }
  }
#endif /* LLVM_OLD_DEBUG_API */
}

static bool isBlacklisted(const Function *F) {
  static const SmallVector<std::string, 8> Blacklist = {
    "asan.",
    "llvm.",
    "sancov.",
    "__ubsan_handle_",
    "free",
    "malloc",
    "calloc",
    "realloc"
  };

  for (auto const &BlacklistFunc : Blacklist) {
    if (F->getName().startswith(BlacklistFunc)) {
      return true;
    }
  }

  return false;
}

bool AFLCoverage::runOnModule(Module &M) {

  bool is_dynfuzz = false;
  bool is_dynfuzz_preprocessing = false;

  if (!TargetsFile.empty() && !DistanceFile.empty()) {
    FATAL("Cannot specify both '-targets' and '-distance'!");
    return false;
  }

  std::map<std::string, int> targets;  // target -> weight mapping
  std::map<std::string, bb_dist_info> bb_to_dis;

  if (!TargetsFile.empty()) {

    if (OutDirectory.empty()) {
      FATAL("Provide output directory '-outdir <directory>'");
      return false;
    }

    targets = read_targets(TargetsFile);

    is_dynfuzz_preprocessing = true;

  } else if (!DistanceFile.empty()) {

    std::ifstream cf(DistanceFile);
    if (cf.is_open()) {

      std::string line;
      while (getline(cf, line)) {

        std::vector<std::string> parts;
        split_csv_line(line, parts);
        if (parts.size() < 2) continue;

        std::string bb_name = parts[0];
        int bb_dis = (int)(100.0 * atof(parts[1].c_str()));
        int target_idx = -1;
        int target_dist = -1;
        if (parts.size() >= 3) target_idx = atoi(parts[2].c_str());
        if (parts.size() >= 4) target_dist = atoi(parts[3].c_str());

        auto it = bb_to_dis.find(bb_name);
        if (it == bb_to_dis.end()) {
          bb_to_dis.emplace(bb_name, bb_dist_info{bb_dis, target_idx, target_dist});
        } else {
          bb_dist_info &cur = it->second;
          bool replace = false;

          if (target_dist >= 0) {
            if (cur.target_dist < 0) {
              replace = true;
            } else if (target_dist < cur.target_dist) {
              replace = true;
            } else if (target_dist == cur.target_dist && bb_dis < cur.distance) {
              replace = true;
            }
          } else if (cur.target_dist < 0 && bb_dis < cur.distance) {
            replace = true;
          }

          if (replace) {
            cur.distance = bb_dis;
            cur.target_idx = target_idx;
            cur.target_dist = target_dist;
          }
        }

      }
      cf.close();

      is_dynfuzz = true;

    } else {
      FATAL("Unable to find %s.", DistanceFile.c_str());
      return false;
    }

  }

  /* Show a banner */

  char be_quiet = 0;

  if (isatty(2) && !getenv("AFL_QUIET")) {

    if (is_dynfuzz || is_dynfuzz_preprocessing)
      SAYF(cCYA "dynfuzz-llvm-pass (yeah!) " cBRI VERSION cRST " (%s mode)\n",
           (is_dynfuzz_preprocessing ? "preprocessing" : "distance instrumentation"));
    else
      SAYF(cCYA "afl-llvm-pass " cBRI VERSION cRST " by <lszekeres@google.com>\n");


  } else be_quiet = 1;

  /* Decide instrumentation ratio */

  char* inst_ratio_str = getenv("AFL_INST_RATIO");
  unsigned int inst_ratio = 100;

  if (inst_ratio_str) {

    if (sscanf(inst_ratio_str, "%u", &inst_ratio) != 1 || !inst_ratio ||
        inst_ratio > 100)
      FATAL("Bad value of AFL_INST_RATIO (must be between 1 and 100)");

  }

  /* Default: Not selective */
  char* is_selective_str = getenv("DYNFUZZ_SELECTIVE");
  unsigned int is_selective = 0;

  if (is_selective_str && sscanf(is_selective_str, "%u", &is_selective) != 1)
    FATAL("Bad value of DYNFUZZ_SELECTIVE (must be 0 or 1)");

  char* dinst_ratio_str = getenv("DYNFUZZ_INST_RATIO");
  unsigned int dinst_ratio = 100;

  if (dinst_ratio_str) {

    if (sscanf(dinst_ratio_str, "%u", &dinst_ratio) != 1 || !dinst_ratio ||
        dinst_ratio > 100)
      FATAL("Bad value of DYNFUZZ_INST_RATIO (must be between 1 and 100)");

  }

  /* Instrument all the things! */

  int inst_blocks = 0;

  if (is_dynfuzz_preprocessing) {

    MetadataLock metadata_lock(OutDirectory);

    std::ofstream bbnames(OutDirectory + "/BBnames.txt", std::ofstream::out | std::ofstream::app);
    std::ofstream bbcalls(OutDirectory + "/BBcalls.txt", std::ofstream::out | std::ofstream::app);
    std::ofstream fnames(OutDirectory + "/Fnames.txt", std::ofstream::out | std::ofstream::app);
    std::ofstream ftargets(OutDirectory + "/Ftargets.txt", std::ofstream::out | std::ofstream::app);
    if (!bbnames || !bbcalls || !fnames || !ftargets)
      FATAL("Cannot write preprocessing metadata in %s", OutDirectory.c_str());

    /* Create dot-files directory */
    std::string dotfiles(OutDirectory + "/dot-files");
    if (sys::fs::create_directory(dotfiles)) {
      FATAL("Could not create directory %s.", dotfiles.c_str());
    }

    for (auto &F : M) {

      bool has_BBs = false;
      std::string funcName = F.getName().str();

      /* Black list of function names */
      if (isBlacklisted(&F)) {
        continue;
      }

      bool is_target = false;
      int target_weight = 0;  // Store weight for this target function
      for (auto &BB : F) {

        std::string bb_name("");
        std::string filename;
        unsigned line;

        for (auto &I : BB) {
          getDebugLoc(&I, filename, line);

          /* Don't worry about external libs */
          static const std::string Xlibs("/usr/");
          if (filename.empty() || line == 0 || !filename.compare(0, Xlibs.size(), Xlibs))
            continue;

          std::size_t found = filename.find_last_of("/\\");
          if (found != std::string::npos)
            filename = filename.substr(found + 1);

          if (bb_name.empty()) 
            bb_name = filename + ":" + std::to_string(line);
          
          {
            for (auto &target_entry : targets) {
              std::string target = target_entry.first;  // target location
              int weight = target_entry.second;  // target weight
              
              std::size_t found = target.find_last_of("/\\");
              if (found != std::string::npos)
                target = target.substr(found + 1);
            
              std::size_t pos = target.find_last_of(":");
              std::string target_file = target.substr(0, pos);
              unsigned int target_line = atoi(target.substr(pos + 1).c_str());
            
              if (!target_file.compare(filename) && target_line == line) {
                is_target = true;
                target_weight = std::max(target_weight, weight);  // Keep max weight
              }
            
            }
          }

          if (auto *c = dyn_cast<CallInst>(&I)) {

            std::size_t found = filename.find_last_of("/\\");
            if (found != std::string::npos)
              filename = filename.substr(found + 1);

            if (auto *CalledF = c->getCalledFunction()) {
              if (!isBlacklisted(CalledF))
                bbcalls << bb_name << "," << CalledF->getName().str() << "\n";
            }
          }
        }

        if (!bb_name.empty()) {

          BB.setName(bb_name + ":");
          if (!BB.hasName()) {
            std::string newname = bb_name + ":";
            Twine t(newname);
            SmallString<256> NameData;
            StringRef NameRef = t.toStringRef(NameData);
            MallocAllocator Allocator;
            BB.setValueName(ValueName::Create(NameRef, Allocator));
          }

          bbnames << BB.getName().str() << "\n";
          has_BBs = true;

#ifdef DYNFUZZ_TRACING
          auto *TI = BB.getTerminator();
          IRBuilder<> Builder(TI);

          Value *bbnameVal = Builder.CreateGlobalStringPtr(bb_name);
          Type *Args[] = {
              Type::getInt8PtrTy(M.getContext()) //uint8_t* bb_name
          };
          FunctionType *FTy = FunctionType::get(Type::getVoidTy(M.getContext()), Args, false);
          auto instrumented = M.getOrInsertFunction("llvm_profiling_call", FTy);
          Builder.CreateCall(instrumented, {bbnameVal});
#endif

        }
      }

      if (has_BBs) {
        /* Print CFG */
        std::string cfgFileName = dotfiles + "/cfg." + funcName + ".dot";
        std::error_code EC;
        raw_fd_ostream cfgFile(cfgFileName, EC, sys::fs::OF_None);
        if (!EC) {
          WriteGraph(cfgFile, &F, true);
        }

        if (is_target)
          ftargets << F.getName().str() << " " << target_weight << "\n";
        fnames << F.getName().str() << "\n";
      }
    }
    bbnames.flush(); bbcalls.flush(); fnames.flush(); ftargets.flush();
    if (!bbnames || !bbcalls || !fnames || !ftargets)
      FATAL("Failed writing preprocessing metadata in %s", OutDirectory.c_str());

  } else {
    /* Distance instrumentation */

    LLVMContext &C = M.getContext();
    IntegerType *Int8Ty  = IntegerType::getInt8Ty(C);
    IntegerType *Int32Ty = IntegerType::getInt32Ty(C);
    IntegerType *Int64Ty = IntegerType::getInt64Ty(C);

#if defined(__x86_64__) || defined(__aarch64__) || defined(__arm64__)
    IntegerType *LargestType = Int64Ty;
    ConstantInt *MapCntLoc = ConstantInt::get(LargestType, DYNFUZZ_DISTANCE_COUNT_OFFSET);
#else
    IntegerType *LargestType = Int32Ty;
    ConstantInt *MapCntLoc = ConstantInt::get(LargestType, DYNFUZZ_DISTANCE_COUNT_OFFSET);
#endif
    ConstantInt *MapDistLoc = ConstantInt::get(LargestType, DYNFUZZ_DISTANCE_OFFSET);
    ConstantInt *One = ConstantInt::get(LargestType, 1);

    /* Get globals for the SHM region and the previous location. Note that
       __afl_prev_loc is thread-local. */

    GlobalVariable *AFLMapPtr =
        new GlobalVariable(M, PointerType::get(Int8Ty, 0), false,
                           GlobalValue::ExternalLinkage, 0, "__afl_area_ptr");

    GlobalVariable *AFLPrevLoc = new GlobalVariable(
        M, Int32Ty, false, GlobalValue::ExternalLinkage, 0, "__afl_prev_loc",
        0, GlobalVariable::GeneralDynamicTLSModel, 0, false);

    for (auto &F : M) {

      int distance = -1;
      int target_idx = -1;
      int target_dist = -1;

      for (auto &BB : F) {

        distance = -1;
        target_idx = -1;
        target_dist = -1;

        if (is_dynfuzz) {

          std::string bb_name;
          for (auto &I : BB) {
            std::string filename;
            unsigned line;
            getDebugLoc(&I, filename, line);

            if (filename.empty() || line == 0)
              continue;
            std::size_t found = filename.find_last_of("/\\");
            if (found != std::string::npos)
              filename = filename.substr(found + 1);

            bb_name = filename + ":" + std::to_string(line);
            break;
          }

          if (!bb_name.empty()) {

            auto distance_entry = bb_to_dis.find(bb_name);
            if (distance_entry == bb_to_dis.end()) {

              if (is_selective)
                continue;

            } else {

              /* Find distance for BB */

              if (AFL_R(100) < dinst_ratio) {
                auto it = distance_entry;
                if (it != bb_to_dis.end()) {
                  distance = it->second.distance;
                  target_idx = it->second.target_idx;
                  target_dist = it->second.target_dist;
                }

              }
            }
          }
        }

        BasicBlock::iterator IP = BB.getFirstInsertionPt();
        IRBuilder<> IRB(&(*IP));

        if (AFL_R(100) >= inst_ratio) continue;

        /* Make up cur_loc */

        unsigned int cur_loc = AFL_R(MAP_SIZE);

        ConstantInt *CurLoc = ConstantInt::get(Int32Ty, cur_loc);

        /* Load prev_loc */

        LoadInst *PrevLoc = IRB.CreateLoad(AFLPrevLoc);
        PrevLoc->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));
        Value *PrevLocCasted = IRB.CreateZExt(PrevLoc, IRB.getInt32Ty());

        /* Load SHM pointer */

        LoadInst *MapPtr = IRB.CreateLoad(AFLMapPtr);
        MapPtr->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));
        Value *MapPtrIdx =
            IRB.CreateGEP(MapPtr, IRB.CreateXor(PrevLocCasted, CurLoc));

        /* Update bitmap */

        LoadInst *Counter = IRB.CreateLoad(MapPtrIdx);
        Counter->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));
        Value *Incr = IRB.CreateAdd(Counter, ConstantInt::get(Int8Ty, 1));
        IRB.CreateStore(Incr, MapPtrIdx)
           ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

        /* Set prev_loc to cur_loc >> 1 */

        StoreInst *Store =
            IRB.CreateStore(ConstantInt::get(Int32Ty, cur_loc >> 1), AFLPrevLoc);
        Store->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

        if (distance >= 0) {

          ConstantInt *Distance =
              ConstantInt::get(LargestType, (unsigned) distance);

          /* Add distance to shm[MAPSIZE] */

          Value *MapDistPtr = IRB.CreateBitCast(
              IRB.CreateGEP(MapPtr, MapDistLoc), LargestType->getPointerTo());
          LoadInst *MapDist = IRB.CreateLoad(MapDistPtr);
          MapDist->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          Value *IncrDist = IRB.CreateAdd(MapDist, Distance);
          IRB.CreateStore(IncrDist, MapDistPtr)
              ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          /* Increase count at shm[MAPSIZE + (4 or 8)] */

          Value *MapCntPtr = IRB.CreateBitCast(
              IRB.CreateGEP(MapPtr, MapCntLoc), LargestType->getPointerTo());
          LoadInst *MapCnt = IRB.CreateLoad(MapCntPtr);
          MapCnt->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          Value *IncrCnt = IRB.CreateAdd(MapCnt, One);
          IRB.CreateStore(IncrCnt, MapCntPtr)
              ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

        }

        if (target_idx >= 0 && target_idx < MAX_TARGETS && target_dist >= 0) {

          u64 base = DYNFUZZ_TARGET_DIST_OFFSET +
                     static_cast<u64>(target_idx) * DYNFUZZ_TARGET_ENTRY_SIZE;
          ConstantInt *TargetDistLoc =
              ConstantInt::get(LargestType, base);
          ConstantInt *TargetCntLoc =
              ConstantInt::get(LargestType, base + (DYNFUZZ_TARGET_ENTRY_SIZE / 2));

          ConstantInt *TargetDistance =
              ConstantInt::get(LargestType, (unsigned) target_dist);

          Value *TargetDistPtr = IRB.CreateBitCast(
              IRB.CreateGEP(MapPtr, TargetDistLoc), LargestType->getPointerTo());
          LoadInst *TargetDist = IRB.CreateLoad(TargetDistPtr);
          TargetDist->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          Value *IncrTargetDist = IRB.CreateAdd(TargetDist, TargetDistance);
          IRB.CreateStore(IncrTargetDist, TargetDistPtr)
              ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          Value *TargetCntPtr = IRB.CreateBitCast(
              IRB.CreateGEP(MapPtr, TargetCntLoc), LargestType->getPointerTo());
          LoadInst *TargetCnt = IRB.CreateLoad(TargetCntPtr);
          TargetCnt->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

          Value *IncrTargetCnt = IRB.CreateAdd(TargetCnt, One);
          IRB.CreateStore(IncrTargetCnt, TargetCntPtr)
              ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));

        }

        /* Mark target hit flag when executing a target BB (distance 0). */
        if (target_idx >= 0 && target_idx < MAX_TARGETS && target_dist == 0) {
          u64 hit_off = DYNFUZZ_TARGET_HIT_OFFSET + (u64)target_idx;
          ConstantInt *HitLoc =
              ConstantInt::get(LargestType, hit_off);
          Value *HitPtr = IRB.CreateGEP(MapPtr, HitLoc);
          IRB.CreateStore(ConstantInt::get(Int8Ty, 1), HitPtr)
              ->setMetadata(M.getMDKindID("nosanitize"), MDNode::get(C, None));
        }

        inst_blocks++;

      }
    }
  }

  /* Say something nice. */

  if (!is_dynfuzz_preprocessing && !be_quiet) {

    if (!inst_blocks) WARNF("No instrumentation targets found.");
    else OKF("Instrumented %u locations (%s mode, ratio %u%%, dist. ratio %u%%).",
             inst_blocks,
             getenv("AFL_HARDEN")
             ? "hardened"
             : ((getenv("AFL_USE_ASAN") || getenv("AFL_USE_MSAN"))
               ? "ASAN/MSAN" : "non-hardened"),
             inst_ratio, dinst_ratio);

  }

  return true;

}


static void registerAFLPass(const PassManagerBuilder &,
                            legacy::PassManagerBase &PM) {

  PM.add(new AFLCoverage());

}


static RegisterStandardPasses RegisterAFLPass(
    PassManagerBuilder::EP_OptimizerLast, registerAFLPass);

static RegisterStandardPasses RegisterAFLPass0(
    PassManagerBuilder::EP_EnabledOnOptLevel0, registerAFLPass);
