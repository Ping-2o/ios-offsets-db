// Terminus target profile for iPhone18,5 24A446 generated from data/offsets.db
    {
        .identifier = "iphone18,5-24a446",
        .machine = "iPhone18,5",
        .build = "24A446",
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
        .imageSize = 0x4af4000ULL,
        .traceRingBase = 0xfffffe000baba670ULL,
        .traceRingCounter = 0xfffffe000bad2670ULL,
        .scratchBase = 0xfffffe000bacf670ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000ac70000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b84c128ULL,
        .hostVMInfo64DataBase = 0xfffffe000b94d030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b84c218ULL,
        .bulkReadDataBase = 0xfffffe000b94d2ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b84c150ULL,
        .bulkReadAckDataBase = 0xfffffe000b94d1d0ULL,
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
