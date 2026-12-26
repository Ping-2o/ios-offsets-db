// Terminus target profile for iPhone18,3 24A5390f generated from data/offsets.db
    {
        .identifier = "iphone18,3-24a5390f",
        .machine = "iPhone18,3",
        .build = "24A5390f",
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
        .imageSize = 0x498c000ULL,
        .traceRingBase = 0xfffffe000b953f60ULL,
        .traceRingCounter = 0xfffffe000b96bf60ULL,
        .scratchBase = 0xfffffe000b968f60ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000ab00000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b6e8168ULL,
        .hostVMInfo64DataBase = 0xfffffe000b7e9030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b6e8258ULL,
        .bulkReadDataBase = 0xfffffe000b7e92ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b6e8190ULL,
        .bulkReadAckDataBase = 0xfffffe000b7e91d0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2700,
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
