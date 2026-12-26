// Terminus target profile for iPhone17,5 24B5099f generated from data/offsets.db
    {
        .identifier = "iphone17,5-24b5099f",
        .machine = "iPhone17,5",
        .build = "24B5099f",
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
        .imageSize = 0x4a08000ULL,
        .traceRingBase = 0xfffffff00b9cdb10ULL,
        .traceRingCounter = 0xfffffff00b9e5b10ULL,
        .scratchBase = 0xfffffff00b9e2b10ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffff00abac000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffff00b778168ULL,
        .hostVMInfo64DataBase = 0xfffffff00b867030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffff00b778258ULL,
        .bulkReadDataBase = 0xfffffff00b8672ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffff00b778190ULL,
        .bulkReadAckDataBase = 0xfffffff00b8671d0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x0,
        .readSinkLowPlane = 235,
        .readSinkHighPlane = 236,
        .hwxCPUSubtype = 9,
        .readTemplate = "read_s9_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "87ded250e2962d0ca0831c8c9eb0a189481e6522b9f509feba7fcc4625a0ad91",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 91,
        .writeHighPlane = 92,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s9_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "9c04e4cff00cd8635cbf1cb25544193eb613a52d53461d7d3206fe166ff65cfe",
        .zeroMapCount = 1,
    },
