import asyncio

from app.parsers.med103 import Med103Parser


async def main():
    # parser = KDLParser()
    # items = await parser.parse(CITY_URLS["astana"])
    # print(f"Спарсено: {len(items)} услуг")
    # for item in items[:5]:
    #     print(f"  {item.name_raw} | {item.price_kzt} ₸ | {item.duration_days} дн.")

    # parser3 = HelixParser()
    # items3 = await parser3.parse(HELIX_URLS["almaty"])
    # print(f"Helix Алматы: {len(items3)} услуг")
    # for item in items3[:5]:
    #     print(f"  {item.name_raw} | {item.price_kzt} ₸ | {item.duration_days} дн.")

    parser = Med103Parser()
    items = await parser.parse("almaty:10182623:10183683")
    print(f"103.kz Алматы ОАК: {len(items)} услуг")
    for item in items[:5]:
        print(f"  {item.name_raw} | {item.price_kzt} ₸")


asyncio.run(main())
