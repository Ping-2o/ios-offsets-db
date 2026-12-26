// Terminus target profile for iPhone17,1 24A5408d generated from data/offsets.db
    {
        .identifier = "iphone17,1-24a5408d",
        .machine = "iPhone17,1",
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
        .staticKernelBase = 0xfffffff00700c000ULL,
        .imageSize = 0x4958000ULL,
        .traceRingBase = 0xfffffff00b920180ULL,
        .traceRingCounter = 0xfffffff00b938180ULL,
        .scratchBase = 0xfffffff00b935180ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffff00aaf8000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffff00b6cc168ULL,
        .hostVMInfo64DataBase = 0xfffffff00b7ba030ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffff00b6cc258ULL,
        .bulkReadDataBase = 0xfffffff00b7ba2ccULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffff00b6cc190ULL,
        .bulkReadAckDataBase = 0xfffffff00b7ba1d0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2710,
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
