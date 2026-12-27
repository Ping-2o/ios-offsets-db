// Terminus target profile for iPad14,10 24A5390f generated from data/offsets.db
    {
        .identifier = "ipad14,10-24a5390f",
        .machine = "iPad14,10",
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
        .imageSize = 0x4958000ULL,
        .traceRingBase = 0xfffffe000b921048ULL,
        .traceRingCounter = 0xfffffe000b939048ULL,
        .scratchBase = 0xfffffe000b936048ULL,
        .scratchSize = 0x3000ULL,
        .textExecBase = 0xfffffe000ab88000ULL,
        .textExecProbeSize = 0x100000ULL,
        .hostVMInfo64ControlBase = 0xfffffe000b728130ULL,
        .hostVMInfo64DataBase = 0xfffffe000b7b8920ULL,
        .hostVMInfo64Size = 0x1a0,
        .bulkReadControlBase = 0xfffffe000b728220ULL,
        .bulkReadDataBase = 0xfffffe000b7b8bbcULL,
        .bulkReadFlavor = 3,
        .bulkReadCount = 4,
        .bulkReadAckControlBase = 0xfffffe000b728158ULL,
        .bulkReadAckDataBase = 0xfffffe000b7b8ac0ULL,
        .bulkReadAckFlavor = 5,
        .bulkReadAckCount = 12,
        .readPostObjectLinkOffset = 0x2700,
        .readSinkLowPlane = 237,
        .readSinkHighPlane = 238,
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
