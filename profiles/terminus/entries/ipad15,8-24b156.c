// Terminus target profile for iPad15,8 24B156 generated from data/offsets.db
    {
        .identifier = "ipad15,8-24b156",
        .machine = "iPad15,8",
        .build = "24B156",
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
        .imageSize = 0x40e8000ULL,
        .traceRingBase = 0xfffffff00b0b1a08ULL,
        .traceRingCounter = 0xfffffff00b0c9a08ULL,
        .scratchBase = 0xfffffff00afb9000ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffff00a3a0000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffff00aeec0f0ULL,
        .hostVMInfo64DataBase = 0xfffffff00af79650ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffff00aeec1e0ULL,
        .bulkReadDataBase = 0xfffffff00af798ecULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffff00aeec118ULL,
        .bulkReadAckDataBase = 0xfffffff00af797f0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x0,
        .readSinkLowPlane = 235,
        .readSinkHighPlane = 236,
        .hwxCPUSubtype = 6,
        .readTemplate = "read_s6_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "51f58675461f9581c129241d1a24dd031802d291e31c96b8470df7eb5407ba9a",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 91,
        .writeHighPlane = 92,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s6_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "033b23a9b4f4d9cca3fd2621b0ffca87e0aa706f16e91f66a9d2d991206ff931",
        .zeroMapCount = 1,
    },
