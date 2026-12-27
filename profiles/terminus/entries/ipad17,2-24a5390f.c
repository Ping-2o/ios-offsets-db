// Terminus target profile for iPad17,2 24A5390f generated from data/offsets.db
    {
        .identifier = "ipad17,2-24a5390f",
        .machine = "iPad17,2",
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
        .imageSize = 0x4bc8000ULL,
        .traceRingBase = 0xfffffe000bb8f810ULL,
        .traceRingCounter = 0xfffffe000bba7810ULL,
        .scratchBase = 0xfffffe000bba4810ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000acd4000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b8c4168ULL,
        .hostVMInfo64DataBase = 0xfffffe000b9c5030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b8c4258ULL,
        .bulkReadDataBase = 0xfffffe000b9c52ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b8c4190ULL,
        .bulkReadAckDataBase = 0xfffffe000b9c51d0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2700,
        .readSinkLowPlane = 237,
        .readSinkHighPlane = 238,
        .hwxCPUSubtype = 9,
        .readTemplate = "read_s9_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "87ded250e2962d0ca0831c8c9eb0a189481e6522b9f509feba7fcc4625a0ad91",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 93,
        .writeHighPlane = 94,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s9_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "9c04e4cff00cd8635cbf1cb25544193eb613a52d53461d7d3206fe166ff65cfe",
        .zeroMapCount = 1,
    },
