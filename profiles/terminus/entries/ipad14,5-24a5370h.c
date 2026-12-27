// Terminus target profile for iPad14,5 24A5370h generated from data/offsets.db
    {
        .identifier = "ipad14,5-24a5370h",
        .machine = "iPad14,5",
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
        .staticKernelBase = 0xfffffe000700c000ULL,
        .imageSize = 0x4830000ULL,
        .traceRingBase = 0xfffffe000b7ef348ULL,
        .traceRingCounter = 0xfffffe000b807348ULL,
        .scratchBase = 0xfffffe000b839000ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000aa64000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b5f8130ULL,
        .hostVMInfo64DataBase = 0xfffffe000b687920ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b5f8220ULL,
        .bulkReadDataBase = 0xfffffe000b687bbcULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b5f8158ULL,
        .bulkReadAckDataBase = 0xfffffe000b687ac0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2700,
        .readSinkLowPlane = 235,
        .readSinkHighPlane = 236,
        .hwxCPUSubtype = 5,
        .readTemplate = "read_s5_template",
        .readTemplateSize = 65536,
        .readTemplateSHA256 = "ef3ebb89ef0c1b8b6cbd6abbe72ec41566f9999e97697b9d76639006173b27c5",
        .writeTemplate = "write_max_template",
        .writeTemplateSize = 81920,
        .writeTemplateSHA256 = "e42142a4703dc6f575eda8ce3b3044a77a4b35b51b22a731455c3585d188e280",
        .writeLowPlane = 93,
        .writeHighPlane = 94,
        .exactBindVectorOffset = 0x160,
        .exactWriteTemplate = "write_exact6_template",
        .exactWriteTemplateSize = 81920,
        .exactWriteTemplateSHA256 = "8c176a4379c7c7ad30558ba5452c3f1f573f7b3bb430ddff48ae14a08cc8b636",
        .zeroTemplate = "zero_s5_template",
        .zeroTemplateSize = 65536,
        .zeroTemplateSHA256 = "6b0c943a9b5549ab0fc09b2e74ced549f70cb5cbee89050a6475ea4dada0c8fc",
        .zeroMapCount = 1,
    },
