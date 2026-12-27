// Terminus target profile for iPad13,17 24A5408d generated from data/offsets.db
    {
        .identifier = "ipad13,17-24a5408d",
        .machine = "iPad13,17",
        .build = "24A5408d",
        .capabilities = KRWCapabilityBootKCRead |
            KRWCapabilityBootKCWrite |
            KRWCapabilityUnalignedBufferIO |
            KRWCapabilityExactRelayRestore |
            KRWCapabilityArbitraryMappedRead |
            KRWCapabilityArbitraryMappedWrite |
            KRWCapabilityCrossQwordIO |
            KRWCapabilityCrossPageIO |
            KRWCapabilityNeighborPreserving |
            KRWCapabilityNoTargetZero |
            KRWCapabilityPersistentLifecycle,
        .staticKernelBase = 0xfffffe000700c000ULL,
        .imageSize = 0x46f0000ULL,
        .traceRingBase = 0xfffffe000b6b6240ULL,
        .traceRingCounter = 0xfffffe000b6ce240ULL,
        .scratchBase = 0xfffffe000b6f9000ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000a928000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b4cc130ULL,
        .hostVMInfo64DataBase = 0xfffffe000b55c920ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b4cc220ULL,
        .bulkReadDataBase = 0xfffffe000b55cbbcULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b4cc158ULL,
        .bulkReadAckDataBase = 0xfffffe000b55cac0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2710,
        .readSinkLowPlane = 237,
        .readSinkHighPlane = 238,
        .hwxCPUSubtype = 4,
        .readTemplate = "read_s4_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "33c2fa3e3ec07e7edb7c69f44db9980f0ce341d915b0d82d60f5d037522973a0",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 93,
        .writeHighPlane = 94,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s4_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "6c23e162d4ac06c92fb962f164aa2db35feaef1a6814e0fc3d024ea2a00fdb0a",
        .zeroMapCount = 1,
    },
