import rasterio
from rasterio.enums import Resampling
import geopandas as gpd
import numpy as np
from rasterio.features import shapes
import os
from shapely.geometry import shape
import pandas as pd
import shutil
from shapely.validation import make_valid

#imputs
raiz = "C:/Users/luan.faria/Desktop/cod_luan/cod/SIGMA/cod/Reclass_automatic/J2"
shp = 'BASE_TALHOES_NDVI_AGROBAE_BAEPENDI_J2_2025.shp'
ervas= ''

# PASTAS
PASTA_SHAPES = os.path.join(raiz, 'Vetores/shape/', shp )
PASTA_IDADE = os.path.join(raiz, 'Vetores/shape/IDADE/')
PASTA_RESAMPLE = os.path.join(raiz, 'Imagens/NDVI/RES/')
SHAPE_ERVAS = os.path.join(raiz, 'Vetores/shape/', ervas)

SAIDA='C:/CLASSIFICACAO/'
RECLASS='C:/CLASSIFICACAO/REC/'
VETORIZADO='C:/CLASSIFICACAO/VETOR/'
INTERSECT='C:/CLASSIFICACAO/INTERSECT/'#imputs
MERGE='C:/CLASSIFICACAO/MERGE/'
DESCOMPRIMIR='C:/CLASSIFICACAO/DESC/'
MERGE_ERVAS='C:/CLASSIFICACAO/MERGE_ERVAS/'


os.makedirs(os.path.join(SAIDA, 'REC'), exist_ok=True)
os.makedirs(os.path.join(SAIDA, 'VETOR'), exist_ok=True)
os.makedirs(os.path.join(SAIDA, 'INTERSECT'), exist_ok=True)
os.makedirs(os.path.join(SAIDA, 'MERGE'), exist_ok=True)
os.makedirs(os.path.join(SAIDA, 'MERGE_ERVAS'), exist_ok=True)
os.makedirs(os.path.join(SAIDA, 'DESC'), exist_ok=True)


#corrigir_geometria(shp)
def corrigir_geometria(geometry):
    if not geometry.is_valid:  # Verifica se a geometria é inválida
        try:
            # Tenta usar o make_valid se disponível
            geometry = make_valid(geometry)
        except Exception:
            # Caso falhe, usa buffer de 0 como fallback
            geometry = geometry.buffer(0)
    return geometry

def descomprimir_raster():
    print('\nDescompactando img!\n')
    for filename in os.listdir(PASTA_RESAMPLE):
            if filename.endswith('.tif'):
                file = os.path.join(PASTA_RESAMPLE, filename)
                output_file = os.path.join(DESCOMPRIMIR, filename)

                with rasterio.open(file) as src:
                    teste = src.read(1)
                    profile = src.profile
                    profile.update(compress='')  # Desativa a compressão LZW
                with rasterio.open(output_file, "w", **profile) as dst:
                    dst.write(teste, 1)

from collections import defaultdict

def extrair_prefixo(nome):
    partes = nome.split('_')
    if len(partes) > 6:
        return '_'.join(partes[:6])  # RES_EXT_RGB_S2B_20250309T132239_4328
    return None

def identificar_tipo(nome):
    partes = nome.split('_')
    if len(partes) > 1:
        final = partes[-1]
        if final.startswith('MEI'):
            return 'MEI', final
        elif final.startswith('MA'):
            return 'MA', final
        elif final.startswith('CP'):
            return 'CP', final
        elif final.startswith('BIS'):
            return 'BIS', final
        
    return None, None

def agrupar_imagens_por_prefixo(arquivos):
    grupos = defaultdict(lambda: defaultdict(list))
    for nome in arquivos:
        prefixo = extrair_prefixo(nome)
        tipo, final = identificar_tipo(nome)
        if prefixo and tipo:
            grupos[prefixo][tipo].append(nome)
    return grupos

def processo():
    descomprimir_raster()

    arquivos_ndvi = [f for f in os.listdir(PASTA_RESAMPLE) if f.endswith('.tif')]
    grupos = agrupar_imagens_por_prefixo(arquivos_ndvi)

    for prefixo, tipos in grupos.items():
        #print(f"\nProcessando Imagem: {prefixo}")

        for mei_nome in tipos.get('MEI', []):
            print(f"\nProcessando Imagem: {mei_nome}")



            path_mei = os.path.join(PASTA_RESAMPLE, mei_nome)
            with rasterio.open(path_mei) as src:
                data = src.read(1)
                valid = data[data > 0]
                media = np.nanmean(valid)
                desvio = np.nanstd(valid)
                print('Desvio Padrão: ',desvio)
                print('Média: ',media)

                Media = media + desvio / 2
                MediaBaixa = Media - 0.10
                falhas = MediaBaixa - 0.10
                MediaAlta = Media + desvio / 2

            ajustes = {
                'MEI': (0, 0),
                'MA': (-0.005, -0.005),
                'CP': (-0.01, -0.01),
                'BIS': (0, 0),
            }

            for tipo, lista in tipos.items():
                for nome_img in lista:
                    path_img = os.path.join(PASTA_RESAMPLE, nome_img)
                    out_reclass = os.path.join(RECLASS, nome_img)

                    delta_media, delta_baixa = ajustes.get(tipo, (0, 0))
                    M = Media + delta_media
                    MB = MediaBaixa + delta_baixa
                    FA = falhas
                    MA = MediaAlta + delta_media

                    #print(f"{tipo}: {nome_img} \nFalha: {FA:.3f}, \nBaixa: {MB:.3f}, \nMédia: {M:.3f}, \nAlta: {MA:.3f}")

                    with rasterio.open(path_img) as src:
                        data = src.read(1)
                        profile = src.profile
                        profile.update(dtype=rasterio.float32)

                        reclass = np.where(data <= FA, 1,
                                   np.where(data <= MB, 2,
                                   np.where(data <= M, 3,
                                   np.where(data <= MA, 4,
                                   np.where(data <= 1.0, 5, 6)))))

                        with rasterio.open(out_reclass, 'w', **profile) as dst:
                            dst.write(reclass, 1)

            print("Reclassificado\n")

    print("\nVetorizando Raster!")
    import warnings
    warnings.filterwarnings("ignore")

    for reclassificados in os.listdir(RECLASS):
        if reclassificados.endswith('.tif'):
            rec = os.path.join(RECLASS, reclassificados)
            select_file = os.path.join(INTERSECT, 'Intersect_' + reclassificados[8:-4] + '.shp')
            select_file_ = os.path.join(VETORIZADO, 'Vetorizado_' + reclassificados[8:-4] + '.shp')

            with rasterio.open(rec) as src:
                results = ({'properties': {'GRIDCODE': v}, 'geometry': s}
                           for i, (s, v) in enumerate(shapes(src.read(1), transform=src.transform)))

                gdf = gpd.GeoDataFrame.from_features(list(results), src.crs)
                gdf_ = gdf[gdf['GRIDCODE'] != 6]
                gdf_.to_file(select_file_)

            for res in os.listdir(PASTA_IDADE):
                if res.endswith('.shp') and res == reclassificados[8:-4] + '.shp':
                    vetor = gpd.read_file(os.path.join(PASTA_IDADE, res))
                    intersect = vetor.overlay(gdf_, how='intersection')
                    intersect.to_file(select_file)
            print("Intersect ", reclassificados, ' - OK')

    print('\nREALIZANDO O MERGE ENTRE OS INTERSECTS!')
    gdf_intersect = []

    for inter in os.listdir(INTERSECT):
        if inter.endswith('.shp'):
            gdf_2 = gpd.read_file(os.path.join(INTERSECT, inter))
            gdf_intersect.append(gdf_2)

    merge_gdf = gpd.GeoDataFrame(pd.concat(gdf_intersect, ignore_index=True))
    print('\nDISSOLVENDO MERGE!')
    merge_dissolvido = merge_gdf.dissolve(by='GRIDCODE')

    print('\nCALCULANDO VALORES DE BIOMASSA!')
    saida_merge = os.path.join(MERGE, 'dissolvido_colocar_ervas.shp')
    dissolvido = gpd.GeoDataFrame(merge_dissolvido['geometry'])
    dissolvido['AREA_GIS'] = dissolvido.area / 10000
    total = dissolvido['AREA_GIS'].sum()
    print('\nAREA TOTAL SHAPE: ', total, 'ha')
    dissolvido['BIOMASSA'] = dissolvido['AREA_GIS'] / total * 100
    print(dissolvido['BIOMASSA'])

    dissolvido_salva = dissolvido.reset_index()
    dissolvido_salva['GRIDCODE'] = dissolvido_salva['GRIDCODE'].astype(int)
    dissolvido.to_file(saida_merge)
    merge_sem_erva = os.path.join(MERGE_ERVAS, 'merge_sem_erva.shp')
    dissolvido_salva.to_file(merge_sem_erva)

executa= True
while executa:
    processo()
    opcao = 'N'
    if opcao == 'N':
        executa = False
        if ervas.endswith('.shp'):
            print("\nPossui Ervas!")
            final = os.path.join(SAIDA,'INTERSECT'+shp[12:])
            saida_erva_dis = os.path.join(MERGE_ERVAS,'ervas_dis.shp')
            merge_com_erva = os.path.join(MERGE_ERVAS,'merge_final.shp')
            saida_dif = os.path.join(MERGE_ERVAS,'saida_dif_erva.shp')
            
            shapfile = gpd.read_file(os.path.join(PASTA_SHAPES))
            shapfile["geometry"] = shapfile["geometry"].apply(corrigir_geometria)
            shapfile['AREA_GIS']=shapfile.area/10000 #CRIANDO AREA GIS

            for di in os.listdir(MERGE):
                if di.endswith('.shp'):
                    dissolv = gpd.read_file(os.path.join(MERGE,di))
                    erva = gpd.read_file(os.path.join(SHAPE_ERVAS))
                    erva = erva.dropna(subset=["geometry"])  # Remove geometrias None antes de processar
                    erva["geometry"] = erva["geometry"].apply(corrigir_geometria)
                    dissolv["geometry"] = dissolv["geometry"].apply(corrigir_geometria)
        
                    print('\nDissolvendo ervas!\n')
                    ervas_dissolvidas = erva.dissolve() #dissolvendo ervas
                    ervas_dissolvidas.to_file(saida_erva_dis) #estou tentando fazer por parte para saber onde ta dando pau

                    print("Diferença shape intersect com erva!\n")
                    dif= dissolv.overlay(ervas_dissolvidas, how='difference') #dissolve 
                    dif['GRIDCODE']=dif['GRIDCODE'].astype(int)
                    dif.to_file(saida_dif)


                    print("Merge entre ervas e shp!")
                    #ervas_dissolvidas['GRIDCODE'] = 6
                    union = dif.overlay(ervas_dissolvidas, how='union')

                    #verifica se a coluna Gridcode é a coluna index
                    if union.index.name == 'GRIDCODE':
                        union.reset_index(inplace=True)

                    # Verifica o tipo atual da coluna GRIDCODE
                    if not pd.api.types.is_integer_dtype(union['GRIDCODE']):
                        # Converte para inteiro, tratando os valores nulos primeiro
                        union['GRIDCODE'] = union['GRIDCODE'].fillna(6).astype(int)
                    else:
                        # Apenas preenche os nulos com 6
                        union['GRIDCODE'] = union['GRIDCODE'].fillna(6)

                    dissolvido_final = union[['GRIDCODE','geometry']]
                    #dissolvido_final['GRIDCODE']=dissolvido_final['GRIDCODE'].astype(int)
                    dissolvido_final.to_file(merge_com_erva)
        
                    print('\nREALIZANDO INTERSECT ENTRE O SHAPE E O MERGE DISSOLVIDO!')
                    intersect_final= dissolvido_final.overlay(shapfile, how='intersection')
                    intersect_final['AREA_NDVI'] = intersect_final.area/10000
            intersect_final.to_file(final)

            #DELETAR PASTAS
            print('\nDeletando pastas!')
            shutil.rmtree(RECLASS)
            shutil.rmtree(VETORIZADO)
            shutil.rmtree(INTERSECT)
            shutil.rmtree(MERGE)
            shutil.rmtree(MERGE_ERVAS)
            shutil.rmtree(DESCOMPRIMIR)
            print('FINALIZADO!!')
        else:
            print('\nNão Possui Shape de Ervas!\n\nCRIANDO AREA GIS NO SHP')
            shapfile = gpd.read_file(os.path.join(PASTA_SHAPES))
            shapfile["geometry"] = shapfile["geometry"].apply(corrigir_geometria)
            shapfile['AREA_GIS']=shapfile.area/10000 #CRIANDO AREA GIS
            final = os.path.join(SAIDA,'INTERSECT'+shp[12:])
            
            print('\nREALIZANDO INTERSECT ENTRE O SHAPE E O MERGE DISSOLVIDO!')
            
            for d in os.listdir(MERGE):
                if d.endswith('.shp'):
                    dissolvido_ = gpd.read_file(os.path.join(MERGE,d))
                    dissolvido_["geometry"] = dissolvido_["geometry"].apply(corrigir_geometria)
                    dissolvido_final = dissolvido_[['GRIDCODE','geometry']]
                    intersect_final= dissolvido_final.overlay(shapfile, how='intersection')
                    intersect_final['AREA_NDVI'] = intersect_final.area/10000
                    intersect_final['GRIDCODE']=intersect_final['GRIDCODE'].astype(int)
            intersect_final.to_file(final)
           
            #DELETAR PASTAS
            print('\nDeletando pastas!')
            shutil.rmtree(RECLASS)
            shutil.rmtree(VETORIZADO)
            shutil.rmtree(INTERSECT)
            shutil.rmtree(MERGE)
            shutil.rmtree(DESCOMPRIMIR)
            shutil.rmtree(MERGE_ERVAS)
            print('FINALIZADO!!')
            

    

