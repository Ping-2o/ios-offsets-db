// Terminus target profile for iPhone15,5 24A5370h generated from data/offsets.db
    {
        .identifier = "iphone15,5-24a5370h",
        .machine = "iPhone15,5",
        .build = "24A5370h",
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
        .staticKernelBase = 0xfffffff00700c000ULL,
        .imageSize = 0x40b0000ULL,
        .traceRingBase = 0xfffffff00b075070ULL,
        .traceRingCounter = 0xfffffff00b08d070ULL,
        .scratchBase = 0xfffffff00b08a070ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffff00a358000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffff00aeb0130ULL,
        .hostVMInfo64DataBase = 0xfffffff00af3f920ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffff00aeb0220ULL,
        .bulkReadDataBase = 0xfffffff00af3fbbcULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffff00aeb0158ULL,
        .bulkReadAckDataBase = 0xfffffff00af3fac0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2700,
        .readSinkLowPlane = 235,
        .readSinkHighPlane = 236,
        .hwxCPUSubtype = 6,
        .readTemplate = "read_s6_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "51f58675461f9581c129241d1a24dd031802d291e31c96b8470df7eb5407ba9a",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 93,
        .writeHighPlane = 94,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s6_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "033b23a9b4f4d9cca3fd2621b0ffca87e0aa706f16e91f66a9d2d991206ff931",
        .zeroMapCount = 1,
    },
