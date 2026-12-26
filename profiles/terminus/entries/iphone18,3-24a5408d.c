// Terminus target profile for iPhone18,3 24A5408d generated from data/offsets.db
    {
        .identifier = "iphone18,3-24a5408d",
        .machine = "iPhone18,3",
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
        .imageSize = 0x4984000ULL,
        .traceRingBase = 0xfffffe000b94c5e0ULL,
        .traceRingCounter = 0xfffffe000b9645e0ULL,
        .scratchBase = 0xfffffe000b9615e0ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000aaf4000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b6e0168ULL,
        .hostVMInfo64DataBase = 0xfffffe000b7e1030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b6e0258ULL,
        .bulkReadDataBase = 0xfffffe000b7e12ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b6e0190ULL,
        .bulkReadAckDataBase = 0xfffffe000b7e11d0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2710,
        .readSinkLowPlane = 237,
        .readSinkHighPlane = 238,
        .hwxCPUSubtype = 10,
        .readTemplate = "read_s10_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "de8938698eaa106637d8082fb6c2e120b5ebad855eec26caf56160d721c0eb7c",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 93,
        .writeHighPlane = 94,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s10_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "28d98dcf58375515988aa6e2bc721af5a4713a29507e1abfa4ad4bdb532ad2fd",
        .zeroMapCount = 1,
    },
