{% macro lake(name, partitioned=false) %}
  {#- Athena: the Glue table of the same source, made by infra/terraform. A "/" is not allowed in a table name. -#}
  {%- if target.type == 'athena' -%} "raincheck_lake"."{{ name.replace('/', '_') }}"
  {%- elif partitioned -%} read_parquet('{{ env_var("RAINCHECK_LAKE") }}/{{ name }}/*/*.parquet', hive_partitioning=true)
  {%- else -%} read_parquet('{{ env_var("RAINCHECK_LAKE") }}/{{ name }}.parquet') {%- endif -%}
{% endmacro %}

{% test between(model, column_name, low, high) %}
select * from {{ model }} where {{ column_name }} < {{ low }} or {{ column_name }} > {{ high }}
{% endtest %}
